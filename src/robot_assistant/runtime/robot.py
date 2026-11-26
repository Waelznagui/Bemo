from robot_assistant.paths import PROJECT_ROOT
import threading
import queue
import time
import os
from collections import deque
from groq import Groq

from robot_assistant.session_manager import SessionManager
from robot_assistant.voice.action.dispatcher import CommandDispatcher
from dotenv import load_dotenv
from robot_assistant.api import state_bridge
from robot_assistant.api.server import start as start_api_server
from robot_assistant.api.serial_bridge import start_serial_bridge

load_dotenv(PROJECT_ROOT / ".env")

# ── Groq model: llama3-8b-8192 was decommissioned on Aug 30 2025.
# Official replacement: llama-3.1-8b-instant
GROQ_MODEL = "llama-3.1-8b-instant"

SESSION_STARTED_MESSAGE = "Session started. Robot is currently in session. Say 'stop session' to end it."
SESSION_ALREADY_ACTIVE_MESSAGE = "Robot is currently in session. Say 'stop session' to end it."
RAG_SESSION_REQUIRED_MESSAGE = (
    "Robot is currently not in session. Start a session first to ask RAG questions."
)

# ── Fatigue threshold: treat as high fatigue only after this many seconds ──
FATIGUE_HIGH_DURATION_THRESHOLD_SEC = 60   # 60 continuous seconds of high fatigue


class StudyRobotOrchestrator:
    def __init__(self):
        from robot_assistant.voice.main import VoiceListener
        from robot_assistant.vision.vision_loop import VisionPipeline
        from robot_assistant.rag.rag import RAGSystem
        from robot_assistant.voice.tts.engine import TextToSpeech

        self.voice = VoiceListener()
        self.vision = VisionPipeline()
        self.rag = RAGSystem()
        self.tts = TextToSpeech()

        # ── Bug 2 Fix (revised): Dedicated TTS worker thread with its own isolated
        # event loop and a speak-queue.
        #
        # Why not run_coroutine_threadsafe?
        # edge_tts internally creates a ThreadPoolExecutor. When Python starts
        # shutting down (or a daemon thread exits), that executor is torn down and
        # any pending `submit()` call raises:
        #   RuntimeError: cannot schedule new futures after shutdown
        #
        # The safe fix is to give TTS its own long-lived worker thread that owns a
        # NEW event loop and processes speeches one at a time from a queue.
        # The thread is NOT a daemon so it finishes cleanly on exit.
        self._tts_queue: queue.Queue = queue.Queue()
        self._tts_worker_thread = threading.Thread(
            target=self._tts_worker,
            daemon=True,
            name="tts-worker"
        )
        self._tts_worker_thread.start()

        # Initialize Groq Client
        self.llm_client = Groq(api_key=os.environ.get("GROQ_API_KEY", "your_groq_api_key_here"))

        self.session_manager = SessionManager()
        self.dispatcher = CommandDispatcher(self)

        # Register this orchestrator so the API server can call back into it
        state_bridge.orchestrator = self

        # Queues for thread-safe communication
        self.voice_commands: queue.Queue = queue.Queue()
        self.vision_events: queue.Queue = queue.Queue()

        # Shared state
        self.session = {
            "active": False,
            "start_time": time.time(),
            "breaks_taken": 0,
            "fatigue_level": "None",     # "None" | "Low" | "High"
            "fatigue_high_since": None,  # float timestamp — when High fatigue started
            "distraction_since": None,   # float timestamp — when distraction started
            "last_distraction_alert": 0, # float timestamp — last distraction reminder
            "current_state": "normal",
        }

        # Bug fix: use a bounded deque so chat history never grows unbounded
        self.chat_history: deque = deque(maxlen=20)

    # ── Thread launchers ─────────────────────────────────────────────

    def start(self):
        # Launch the FastAPI backend in a daemon thread
        threading.Thread(target=start_api_server, daemon=True, name="api-server").start()
        # Launch the ESP serial bridge
        start_serial_bridge()
        threading.Thread(target=self.voice_loop, daemon=True, name="voice-loop").start()
        threading.Thread(target=self.vision_loop, daemon=True, name="vision-loop").start()
        print("Orchestrator started. API server launching on http://localhost:8000")
        self.main_loop()

    def voice_loop(self):
        while True:
            command = self.voice.listen()   # Blocking
            if command:
                self.voice_commands.put(command)

    def vision_loop(self):
        while True:
            event = self.vision.detect()    # Blocking
            if event:
                self.vision_events.put(event)

    # ── Main loop ────────────────────────────────────────────────────

    def main_loop(self):
        last_llm_check = time.time()

        while True:
            # Tick the session manager for pomodoros
            timer_event = self.session_manager.update_tick()
            if timer_event == "POMODORO_COMPLETE":
                self._speak("Time is up! Great job studying. Take a break.")
                state_bridge.update_many({
                    "is_break": True,
                    "break_remaining_sec": self.session_manager.break_remaining,
                    "session_active": False,
                })
            elif timer_event == "BREAK_COMPLETE":
                self._speak("Break is over! Ready for another round?")
                state_bridge.update_many({
                    "is_break": False,
                    "break_remaining_sec": 0,
                    "session_active": False,
                })

            # Drain vision events
            while not self.vision_events.empty():
                evt = self.vision_events.get()
                self.handle_vision_event(evt)

            # Drain voice commands
            while not self.voice_commands.empty():
                cmd = self.voice_commands.get()
                self.handle_voice_command(cmd)

            # Proactive monitoring (every 30 seconds)
            if time.time() - last_llm_check > 30:
                self.check_proactive_interventions()
                last_llm_check = time.time()

            time.sleep(0.01)  # Prevent busy-waiting

    # ── Event handlers ───────────────────────────────────────────────

    def handle_vision_event(self, evt: dict):
        """
        evt format: {"type": str, "confidence": float, "raw_state": dict}
        Tracks FATIGUE and DISTRACTION as two independent timelines.
        """
        state_type = evt.get('type', 'normal').lower()
        confidence = evt.get('confidence', 0)
        raw = evt.get('raw_state', {})

        self.session["current_state"] = state_type

        # ── Fatigue tracking ─────────────────────────────────────────
        if 'fatigue' in state_type or 'tired' in state_type:
            if float(confidence) > 0.7:
                self.session['fatigue_level'] = "High"
                if self.session['fatigue_high_since'] is None:
                    self.session['fatigue_high_since'] = time.time()
            elif float(confidence) > 0.4:
                self.session['fatigue_level'] = "Low"
                self.session['fatigue_high_since'] = None
            else:
                self.session['fatigue_level'] = "None"
                self.session['fatigue_high_since'] = None
            # Not distracted when fatigued
            self.session['distraction_since'] = None

        # ── Distraction tracking ─────────────────────────────────────
        elif 'distracted' in state_type:
            self.session['fatigue_level'] = "None"
            self.session['fatigue_high_since'] = None
            if self.session['distraction_since'] is None:
                self.session['distraction_since'] = time.time()

        else:
            self.session['fatigue_level'] = "None"
            self.session['fatigue_high_since'] = None
            self.session['distraction_since'] = None

        # Push live vision data to the API state bridge
        state_bridge.update_many({
            "fatigue_level": self.session['fatigue_level'],
            "fatigue_score": round(raw.get('fatigue_score', 0.0), 4),
            "current_state": state_type,
        })

    def handle_voice_command(self, cmd: dict):
        self.dispatcher.dispatch(cmd)

    # ── Proactive intervention ───────────────────────────────────────

    def check_proactive_interventions(self):
        """
        Handles two completely separate intervention scenarios:

        1. DISTRACTION (phone/looking away):
           → Immediately remind to REFOCUS. Never suggest a break.
           → Cooldown: 60 seconds between reminders.

        2. FATIGUE (sustained High fatigue):
           → Only after FATIGUE_HIGH_DURATION_THRESHOLD_SEC of continuous high fatigue.
           → AND only if the user has been studying for at least 20 minutes.
           → May suggest a break.
        """
        session_elapsed_min = (time.time() - self.session['start_time']) / 60

        # ── Case 1: Distraction → remind to focus ────────────────────
        if self.session.get('distraction_since') is not None:
            # Only alert if distracted for more than 15 seconds
            elapsed_distracted = time.time() - self.session['distraction_since']
            last_alert = self.session.get('last_distraction_alert', 0)
            cooldown_passed = (time.time() - last_alert) > 60

            if elapsed_distracted > 15 and cooldown_passed:
                elapsed_min_str = f"{int(session_elapsed_min)} minute{'s' if session_elapsed_min != 1 else ''}"
                prompt = (
                    f"The student has been distracted for {int(elapsed_distracted)} seconds — "
                    "they appear to be using their phone or looking away from their work. "
                    f"They have been studying for {elapsed_min_str}. "
                    "Give them a SHORT (1-2 sentence), firm but friendly reminder to put down "
                    "distractions and refocus on their studies. "
                    "Do NOT suggest a break. Say NO_ACTION only if truly not needed."
                )
                response = self.query_groq_llm(prompt, is_proactive=True)
                if "NO_ACTION" not in response:
                    self._speak(response)
                    self.session['last_distraction_alert'] = time.time()
            return  # Don't also check fatigue during a distraction event

        # ── Case 2: Fatigue → may recommend break ────────────────────
        if self.session['fatigue_level'] != "High":
            return
        if self.session['fatigue_high_since'] is None:
            return
        # Never recommend a break if session is shorter than 20 minutes
        if session_elapsed_min < 20:
            return

        elapsed_fatigue_sec = time.time() - self.session['fatigue_high_since']
        if elapsed_fatigue_sec < FATIGUE_HIGH_DURATION_THRESHOLD_SEC:
            return

        prompt = (
            f"The student has been studying for {int(session_elapsed_min)} minutes and has been "
            f"showing high fatigue signs continuously for {int(elapsed_fatigue_sec)} seconds. "
            "Give them a gentle, caring suggestion to take a short break and rest their eyes. "
            "Keep it to 1-2 sentences. Say NO_ACTION if not yet needed."
        )
        response = self.query_groq_llm(prompt, is_proactive=True)

        if "NO_ACTION" not in response:
            self._speak(response)
            self.session['breaks_taken'] += 1
            self.session['fatigue_high_since'] = time.time() + FATIGUE_HIGH_DURATION_THRESHOLD_SEC

    # ── LLM interface ────────────────────────────────────────────────

    def query_groq_llm(self, user_text: str, is_proactive: bool = False) -> str:
        elapsed_minutes = int((time.time() - self.session['start_time']) / 60)

        is_distracted = 'distracted' in self.session.get('current_state', '')
        session_elapsed_min = int((time.time() - self.session['start_time']) / 60)

        system_prompt = f"""You are a study assistant robot monitoring a live study session.

Session Context:
- Study Duration: {session_elapsed_min} minutes
- Physical State: {self.session['current_state']}
- Fatigue Level: {self.session['fatigue_level']}
- Breaks Taken Today: {self.session['breaks_taken']}
- Is Distracted (phone/looking away): {is_distracted}

STRICT BEHAVIOR RULES — follow these exactly:
1. If the user IS DISTRACTED → your job is to get them to REFOCUS. Tell them to put down distractions and get back to work. Never suggest a break for distraction.
2. If the user is FATIGUED after 20+ minutes of studying → you MAY gently suggest a short break.
3. If the session is UNDER 20 minutes old → NEVER suggest a break, even if fatigued. Encourage them to keep going.
4. For proactive checks (user hasn't spoken) → only speak if action is needed, otherwise reply exactly: NO_ACTION
5. Keep ALL responses SHORT: 1–2 sentences maximum, natural spoken language.
6. Never confuse distraction with tiredness. A student on their phone needs focus, not rest.
"""
        # chat_history is now a deque; cast to list for the API call
        messages = [{"role": "system", "content": system_prompt}]
        for msg in list(self.chat_history)[-4:]:
            messages.append(msg)
        messages.append({"role": "user", "content": user_text})

        try:
            response = self.llm_client.chat.completions.create(
                model=GROQ_MODEL,
                messages=messages,
                max_tokens=150,
                temperature=0.5
            )
            reply = response.choices[0].message.content.strip()

            if not is_proactive:
                self.chat_history.append({"role": "user", "content": user_text})
                self.chat_history.append({"role": "assistant", "content": reply})

            return reply
        except Exception as e:
            print(f"LLM Error: {e}")
            return "I'm having trouble connecting to my brain right now."

    # ── TTS helper ───────────────────────────────────────────────────

    def _tts_worker(self):
        """
        TTS worker — calls speak_sync() which runs edge-tts as a subprocess.
        No asyncio event loop needed. No RuntimeError possible.
        """
        while True:
            text = self._tts_queue.get()
            if text is None:  # Sentinel → shut down
                break
            try:
                self.tts.speak_sync(text)
            except Exception as e:
                print(f"[TTS] Error speaking: {e}")
            finally:
                self._tts_queue.task_done()

    def _speak(self, text: str):
        """Put text on the TTS queue (non-blocking for the caller)."""
        self._tts_queue.put(text)


if __name__ == "__main__":
    orchestrator = StudyRobotOrchestrator()
    orchestrator.start()