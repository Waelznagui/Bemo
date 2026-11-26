"""
Main integration module.
STT → Intent Classification → Entity Extraction → Action Dispatcher → Chatbot Fallback
"""
import logging
import queue   
import sys

import time
import threading
_RAG_TRIGGER_PHRASES = [
    "what is",
    "explain",
    "define",
    "summarize",
    "summary",
    "what does",
    "tell me about",
    "give details",
    "what is written",
]

_RAG_CONTEXT_HINTS = [
    "course",
    "chapter",
    "lesson",
    "document",
    "pdf",
    "file",
    "files",
    "notes",
    "from my course",
    "from my notes",
    "uploaded",
    "content",
    "page",
]

_SESSION_COMMAND_PHRASES = [
    "start session",
    "begin session",
    "start studying",
    "begin studying",
    "start study mode",
    "start focus mode",
    "resume session",
    "continue session",
    "resume studying",
    "continue studying",
    "resume focus mode",
    "continue focus mode",
    "back to work",
    "end break",
    "break over",
    "stop session",
    "end session",
    "stop studying",
    "end study mode",
    "finish session",
    "terminate session",
    "stop the study timer",
]

_STATS_COMMAND_PHRASES = [
    "get stats",
    "show statistics",
    "display stats",
    "how am i doing",
    "show my progress",
    "what are my stats",
    "session statistics",
    "progress report",
    "study report",
    "performance stats",
    "summary of sessions",
    "give me a summary",
]

_BREAK_COMMAND_PHRASES = [
    "take a break",
    "i need a break",
    "break time",
    "pause session",
    "pause the session",
    "pause studying",
    "break now",
    "rest time",
    "quick break",
]

_BREAK_CONTEXT_HINTS = [
    "break",
    "brakes",
    "rest",
    "pause",
]

_FATIGUE_BREAK_PHRASES = [
    "i am tired",
    "i'm tired",
    "im tired",
    "tired",
    "exhausted",
    "sleepy",
    "worn out",
    "burned out",
    "need rest",
    "need a rest",
    "need to rest",
]

_NAVIGATION_VERBS = [
    "move",
    "go",
    "turn",
    "rotate",
    "drive",
    "travel",
    "advance",
    "proceed",
    "navigate",
    "head",
]

_NAVIGATION_HINTS = [
    "meter",
    "meters",
    "m ",
    "degree",
    "degrees",
    "left",
    "right",
    "forward",
    "ahead",
    "straight",
    "north",
    "south",
    "east",
    "west",
]


def _contains_any(text: str, phrases) -> bool:
    return any(phrase in text for phrase in phrases)


def _looks_like_navigation_command(text: str) -> bool:
    return _contains_any(text, _NAVIGATION_VERBS) and _contains_any(
        text, _NAVIGATION_HINTS
    )


def _looks_like_break_command(text: str) -> bool:
    if _contains_any(text, _BREAK_COMMAND_PHRASES):
        return True
    if _contains_any(text, _FATIGUE_BREAK_PHRASES):
        return True
    # Allow explanatory/document-style questions like
    # "tell me about the importance of taking brakes" to route as RAG.
    if _contains_any(text, _RAG_TRIGGER_PHRASES):
        return False
    return _contains_any(text, _BREAK_CONTEXT_HINTS)


def _is_reserved_robot_command(text: str) -> bool:
    """Return True for known non-RAG robot commands.

    This guard protects existing session/stats/break/navigation behaviors
    from being overridden by RAG pre-routing.
    """
    if _contains_any(text, _SESSION_COMMAND_PHRASES):
        return True
    if _contains_any(text, _STATS_COMMAND_PHRASES):
        return True
    if _looks_like_break_command(text):
        return True
    return _looks_like_navigation_command(text)


def is_rag_query(text: str) -> bool:
    """Rule-based detector for document QA requests (RAG intent)."""
    text = text.lower().strip()
    if not text:
        return False

    if _is_reserved_robot_command(text):
        return False

    has_rag_trigger = _contains_any(text, _RAG_TRIGGER_PHRASES)
    has_context_hint = _contains_any(text, _RAG_CONTEXT_HINTS)
    return has_rag_trigger or has_context_hint


def process_text(text: str, intent_classifier, verbose: bool = True) -> str:
    """
    Process recognized text through the full pipeline.

    Parameters
    ----------
    text : str
        Recognized speech text.
    intent_classifier : IntentClassifier
        Loaded intent classifier instance.
    verbose : bool
        Print detailed console output.

    Returns
    -------
    str
        Action result message.
    """
    from robot_assistant.voice.action.dispatcher import dispatch

    # Rule-based pre-routing for document QA before classifier.
    if is_rag_query(text):
        intent = "RAG_QUERY"
        confidence = 1.0
        reason = "RAG pre-route"
        entities = {}
        chatbot_response = ""
    else:
        result = intent_classifier.predict(text)
        intent = result["intent"]
        confidence = result["confidence"]
        reason = result.get("reason", "")
        entities = result.get("parameters", {})
        chatbot_response = result.get("response", "")

    if verbose:
        print(f"\nInput: {text}")
        print(f"Intent: {intent}")
        if reason:
            print(f"Explanation: {reason}")
            
    if intent == "CHATBOT":
        if verbose:
            print(f"Output: {chatbot_response}")
        return chatbot_response

    # Dispatch action
    action_result = dispatch(intent, entities=entities, text=text)

    if action_result == "CHATBOT_FALLBACK":
        if verbose:
            print(f"Output: {chatbot_response}")
        return chatbot_response

    if verbose:
        print(f"Output: {action_result}")

    return action_result


def run_with_stt():
    """Run the full pipeline with live microphone input."""
    from robot_assistant.voice.stt.vosk_stt import create_recognizer, listen
    from robot_assistant.voice.intent.intent_classifier import IntentClassifier

    print("=" * 50)
    print("  Voice-Controlled Robotic System")
    print("  Say 'stop session' or press Ctrl+C to exit")
    print("=" * 50)

    clf = IntentClassifier()
    recognizer = create_recognizer()

    def on_partial(text):
        sys.stdout.write(f"\r  (listening) {text}   ")
        sys.stdout.flush()

    def on_result(text):
        sys.stdout.write("\r" + " " * 60 + "\r")  # clear partial line
        process_text(text, clf)
        return None  # keep listening

    try:
        listen(recognizer, on_partial=on_partial, on_result=on_result)
    except KeyboardInterrupt:
        print("\n[MAIN] Stopped by user.")


def run_text_mode():
    """Run the pipeline with typed text input (no microphone)."""
    from robot_assistant.voice.intent.intent_classifier import IntentClassifier

    print("=" * 50)
    print("  Voice-Controlled Robotic System (Text Mode)")
    print("  Type 'quit' to exit")
    print("=" * 50)

    clf = IntentClassifier()

    while True:
        try:
            text = input("\nYou: ").strip()
            if not text:
                continue
            if text.lower() in ("quit", "exit"):
                print("Goodbye!")
                break
            process_text(text, clf)
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    if "--text" in sys.argv:
        run_text_mode()
    else:
        try:
            run_with_stt()
        except (FileNotFoundError, ImportError) as e:
            print(f"[MAIN] STT unavailable: {e}")
            print("[MAIN] Falling back to text mode…")
            run_text_mode()



# ==========================================
# 3. THE VOICE LISTENER CLASS (Matches Orchestrator)
# ==========================================
class VoiceListener:
    def __init__(self):
        # Import components here to avoid circular imports
        from robot_assistant.voice.stt.vosk_stt import create_recognizer
        from robot_assistant.voice.intent.intent_classifier import IntentClassifier

        self.clf = IntentClassifier()
        self.recognizer = create_recognizer()
        self.speech_queue = queue.Queue()

        # Run STT in the background so it doesn't block the Orchestrator
        threading.Thread(target=self._stt_worker, daemon=True).start()

    def _stt_worker(self):
        from robot_assistant.voice.stt.vosk_stt import listen
        def on_partial(text):
            sys.stdout.write(f"\r  (listening) {text}   ")
            sys.stdout.flush()

        def on_result(text):
            sys.stdout.write("\r" + " " * 60 + "\r")
            text = text.strip()
            if text:
                self.speech_queue.put(text)

        listen(self.recognizer, on_partial=on_partial, on_result=on_result)

    def listen(self):
        """Blocks until speech is detected, then classifies using hints and ML."""
        text = self.speech_queue.get() 
        print(f"\n[VoiceListener] Heard: '{text}'")

        text_lower = text.lower().strip()

        # ── 1. Keyword-based pre-routing (highest priority) ──────────
        # These are checked BEFORE the ML classifier to ensure crisp,
        # deterministic handling of common session commands.
        stop_phrases = ["stop session", "end session", "stop studying",
                        "finish session", "terminate session"]
        start_phrases = ["start session", "begin session", "start studying",
                         "begin studying", "start focus", "start pomodoro"]
        pause_phrases = ["pause session", "pause studying", "take a break",
                         "pause", "break time", "i need a break"]
        resume_phrases = ["resume session", "resume studying", "continue session",
                          "continue studying", "back to work", "end break"]

        if any(p in text_lower for p in stop_phrases) or text_lower == "stop":
            return {"intent": "STOP_SESSION", "text": text, "confidence": 1.0}
        if any(p in text_lower for p in start_phrases):
            return {"intent": "START_SESSION", "text": text, "confidence": 1.0}
        if any(p in text_lower for p in pause_phrases):
            return {"intent": "PAUSE_SESSION", "text": text, "confidence": 1.0}
        if any(p in text_lower for p in resume_phrases):
            return {"intent": "RESUME_SESSION", "text": text, "confidence": 1.0}

        # ── 2. RAG pre-routing ───────────────────────────────────────
        if is_rag_query(text):
            return {"intent": "RAG_QUERY", "text": text, "confidence": 1.0}

        # ── 3. ML classifier fallback ────────────────────────────────
        result = self.clf.predict(text)
        intent_str = result["intent"] if isinstance(result, dict) else str(result)
        confidence = result.get("confidence", 0.5) if isinstance(result, dict) else 0.5

        return {"intent": intent_str, "text": text, "confidence": confidence}
