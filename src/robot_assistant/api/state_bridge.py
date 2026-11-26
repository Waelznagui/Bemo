"""
Shared in-memory state bridge between the Orchestrator (main.py) and
the FastAPI server (api/server.py).

main.py writes here → server.py reads here → WebSocket pushes to frontend.
Zero HTTP overhead between orchestrator and API.
"""
import threading

_lock = threading.Lock()

# Written by orchestrator, read by API server
live_state: dict = {
    "session_active": False,
    "subject": None,
    "subject_color": "#3b82f6",
    "fatigue_level": "None",
    "fatigue_score": 0.0,
    "current_state": "normal",
    "time_remaining_sec": 0,
    "total_elapsed_sec": 0,
    "breaks_taken": 0,
    "pomodoro_duration_min": 25,
    "break_duration_min": 5,
    "break_remaining_sec": 0,
    "is_break": False,
    "session_id": None,
}

# Set by main.py after orchestrator is fully initialized
orchestrator = None


def update(key: str, value) -> None:
    with _lock:
        live_state[key] = value


def update_many(updates: dict) -> None:
    with _lock:
        live_state.update(updates)


def get_snapshot() -> dict:
    with _lock:
        return dict(live_state)
