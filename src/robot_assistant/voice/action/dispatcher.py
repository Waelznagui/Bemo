"""
Action dispatcher: maps intent + entities to robot actions.

Only the class-based CommandDispatcher is used by the orchestrator.
"""

import re
from datetime import datetime
from typing import Dict, Optional


class CommandDispatcher:
    def __init__(self, orchestrator):
        self.orch = orchestrator

    def dispatch(self, command: dict):
        """
        Routes the parsed voice command to the appropriate action.

        The intent string is matched first, then keyword fallbacks are checked
        so common phrases like "stop" always work even if the ML classifier
        returns a different intent.
        """
        intent = command.get('intent', 'UNKNOWN')
        text = command.get('text', '')
        text_lower = text.lower().strip()

        # ── Intent-based routing ─────────────────────────────────────
        if intent == 'RAG_QUERY':
            self._handle_rag(text)
            return
        if intent == 'STOP_SESSION':
            self._handle_stop()
            return
        if intent == 'START_SESSION':
            self._handle_start_pomodoro(text)
            return
        if intent == 'PAUSE_SESSION':
            self._handle_pause()
            return
        if intent == 'RESUME_SESSION':
            self._handle_resume()
            return

        # ── Keyword fallbacks (in case ML classifier got the wrong intent) ──
        if any(p in text_lower for p in ['stop session', 'end session', 'stop studying']) or text_lower == 'stop':
            self._handle_stop()
            return
        if any(p in text_lower for p in ['start session', 'begin session', 'start studying', 'pomodoro']):
            self._handle_start_pomodoro(text)
            return
        if any(p in text_lower for p in ['pause', 'take a break', 'break time']):
            self._handle_pause()
            return
        if any(p in text_lower for p in ['resume', 'continue', 'back to work']):
            self._handle_resume()
            return

        # ── No match → silently ignore ────────────────────────────────
        # The bot only speaks for: session commands, distraction alerts,
        # fatigue suggestions, and RAG queries. Random speech is ignored.
        print(f"[Dispatcher] Ignored unrecognized input: '{text[:50]}'")
        return

    # ── Action handlers ──────────────────────────────────────────────

    def _handle_rag(self, text: str):
        answer = self.orch.rag.answer_question(text)
        self.orch.chat_history.append({"role": "assistant", "content": answer})
        self._safe_speak(answer)

    def _handle_start_pomodoro(self, text: str):
        minutes = 25  # default
        match = re.search(r'(\d+)\s*(minute|min)', text.lower())
        if match:
            minutes = int(match.group(1))

        self.orch.session_manager.start_pomodoro(minutes)
        self.orch.session["active"] = True
        self.orch.session["start_time"] = __import__('time').time()

        # Sync state_bridge so the dashboard sees it immediately
        from robot_assistant.api import state_bridge
        state_bridge.update_many({
            "session_active": True,
            "subject": self.orch.session_manager.current_subject or "General",
            "pomodoro_duration_min": minutes,
            "time_remaining_sec": minutes * 60,
            "total_elapsed_sec": 0,
            "breaks_taken": 0,
        })
        self._safe_speak(f"Pomodoro session started for {minutes} minutes. Let's focus!")

    def _handle_pause(self):
        self.orch.session_manager.pause()
        from robot_assistant.api import state_bridge
        state_bridge.update("session_active", False)
        self._safe_speak("Session paused. Take a breather.")

    def _handle_resume(self):
        self.orch.session_manager.resume()
        from robot_assistant.api import state_bridge
        state_bridge.update("session_active", True)
        self._safe_speak("Session resumed. Let's get back to work.")

    def _handle_stop(self):
        """
        Fully stops the session:
        1. Flush elapsed time in SessionManager
        2. Persist duration to SQLite
        3. Reset state_bridge so the dashboard goes idle
        4. Announce completion
        """
        from robot_assistant.api import state_bridge, database
        import time

        snap = state_bridge.get_snapshot()
        session_id = snap.get("session_id")

        # Get final stats before stopping
        stats = self.orch.session_manager.get_stats()
        duration = stats["total_study_seconds"]
        breaks = stats["breaks_taken"]

        # Stop the timer
        self.orch.session_manager.stop()
        self.orch.session["active"] = False

        # Persist to DB if there's a tracked session
        if session_id:
            now_iso = datetime.now().isoformat()
            subject = snap.get("subject") or ""
            try:
                with database.get_connection() as conn:
                    conn.execute(
                        """UPDATE study_sessions
                           SET end_time = ?, duration_seconds = ?, breaks_taken = ?
                           WHERE id = ?""",
                        (now_iso, duration, breaks, session_id),
                    )
                    conn.execute(
                        "UPDATE subjects SET total_seconds = total_seconds + ? WHERE name = ?",
                        (duration, subject),
                    )
                    conn.commit()
            except Exception as e:
                print(f"[Dispatcher] DB error on stop: {e}")

        # Reset state_bridge
        state_bridge.update_many({
            "session_active": False,
            "subject": None,
            "time_remaining_sec": 0,
            "total_elapsed_sec": 0,
            "breaks_taken": 0,
            "session_id": None,
            "is_break": False,
            "break_remaining_sec": 0,
        })

        mins = int(duration / 60)
        self._safe_speak(f"Session stopped. You studied for {mins} minutes. Great job!")

    def _safe_speak(self, text: str):
        """Delegates to the orchestrator's queue-based TTS worker."""
        self.orch._speak(text)
