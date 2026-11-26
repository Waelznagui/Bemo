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
from robot_assistant.api.server import broadcast_tts

load_dotenv(PROJECT_ROOT / ".env")

GROQ_MODEL = "llama-3.1-8b-instant"
FATIGUE_HIGH_DURATION_THRESHOLD_SEC = 60

class LaptopOrchestrator:
    def __init__(self):
        from robot_assistant.rag.rag import RAGSystem

        self.rag = RAGSystem()
        self.llm_client = Groq(api_key=os.environ.get("GROQ_API_KEY", "your_groq_api_key_here"))
        self.session_manager = SessionManager()
        self.dispatcher = CommandDispatcher(self)

        # Register this orchestrator so the API server can call back into it
        state_bridge.orchestrator = self

        # Queues for thread-safe communication from FastAPI endpoints
        self.voice_commands: queue.Queue = queue.Queue()
        self.vision_events: queue.Queue = queue.Queue()

        self.session = {
            "active": False,
            "start_time": time.time(),
            "breaks_taken": 0,
            "fatigue_level": "None",
            "fatigue_high_since": None,
            "distraction_since": None,
            "last_distraction_alert": 0,
            "current_state": "normal",
        }
        self.chat_history: deque = deque(maxlen=20)

    def start(self):
        # Configure Network IPs
        pi_ip = os.environ.get("PI_IP", "127.0.0.1") 
        
        # 1. PI MICROPHONE: We tell the laptop to read audio from the Pi
        os.environ["PI_AUDIO_STREAM_URL"] = f"ws://{pi_ip}:5000/ws/audio"
        os.environ["LAPTOP_API_URL"] = "http://127.0.0.1:8000"

        # Note: We NO LONGER set PI_VIDEO_STREAM_URL here.
        # This forces VisionPipeline to use the Laptop's local webcam (source=0)

        # 2. LAPTOP TTS: Initialize local TTS so the Laptop speaks out of its speakers
        from robot_assistant.voice.tts.engine import TextToSpeech
        self.tts = TextToSpeech()

        # Launch the FastAPI backend in a daemon thread
        threading.Thread(target=start_api_server, daemon=True, name="api-server").start()
        print("Laptop Orchestrator started. API server launching on http://0.0.0.0:8000")

        # Launch Vision Pipeline natively on laptop (uses Local Webcam)
        from robot_assistant.vision.vision_loop import VisionPipeline
        print("[Laptop] Starting Vision Pipeline (Local Webcam mode)...")
        self.vision = VisionPipeline()

        # Launch Voice Listener natively on laptop (reads from PI_AUDIO_STREAM_URL)
        from robot_assistant.voice.main import VoiceListener
        print("[Laptop] Starting Voice Listener (Network Mic mode)...")
        self.voice = VoiceListener()

        # Voice fetching thread
        threading.Thread(target=self.voice_loop, daemon=True).start()

        self.main_loop()

    def voice_loop(self):
        while True:
            try:
                cmd = self.voice.listen()
                if cmd:
                    # Log the spoken text to a file
                    spoken_text = cmd.get("text", "")
                    if spoken_text:
                        from robot_assistant.paths import DATA_DIR
                        DATA_DIR.mkdir(parents=True, exist_ok=True)
                        with open(DATA_DIR / "transcripts.log", "a", encoding="utf-8") as f:
                            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] User: {spoken_text}\n")
                            
                    self.voice_commands.put(cmd)
            except Exception as e:
                print(f"[Laptop Voice Error] {e}")
                time.sleep(1)

    def main_loop(self):
        last_llm_check = time.time()
        while True:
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

            while not self.vision_events.empty():
                evt = self.vision_events.get()
                self.handle_vision_event(evt)

            while not self.voice_commands.empty():
                cmd = self.voice_commands.get()
                self.handle_voice_command(cmd)

            if time.time() - last_llm_check > 30:
                self.check_proactive_interventions()
                last_llm_check = time.time()

            time.sleep(0.01)

    def handle_vision_event(self, evt: dict):
        state_type = evt.get('type', 'normal').lower()
        confidence = evt.get('confidence', 0)
        raw = evt.get('raw_state', {})

        self.session["current_state"] = state_type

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
            self.session['distraction_since'] = None
        elif 'distracted' in state_type:
            self.session['fatigue_level'] = "None"
            self.session['fatigue_high_since'] = None
            if self.session['distraction_since'] is None:
                self.session['distraction_since'] = time.time()
        else:
            self.session['fatigue_level'] = "None"
            self.session['fatigue_high_since'] = None
            self.session['distraction_since'] = None

        state_bridge.update_many({
            "fatigue_level": self.session['fatigue_level'],
            "fatigue_score": round(raw.get('fatigue_score', 0.0), 4),
            "current_state": state_type,
        })

    def handle_voice_command(self, cmd: dict):
        self.dispatcher.dispatch(cmd)

    def check_proactive_interventions(self):
        session_elapsed_min = (time.time() - self.session['start_time']) / 60
        if self.session.get('distraction_since') is not None:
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
            return

        if self.session['fatigue_level'] != "High":
            return
        if self.session['fatigue_high_since'] is None:
            return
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

    def query_groq_llm(self, user_text: str, is_proactive: bool = False) -> str:
        session_elapsed_min = int((time.time() - self.session['start_time']) / 60)
        is_distracted = 'distracted' in self.session.get('current_state', '')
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

    def _speak(self, text: str):
        """Speak out of the Laptop's speakers"""
        print(f"[Laptop TTS]: {text}")
        try:
            self.tts.speak_sync(text)
        except Exception as e:
            print(f"[Laptop TTS Error]: {e}")

if __name__ == "__main__":
    orchestrator = LaptopOrchestrator()
    orchestrator.start()
