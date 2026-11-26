"""
FastAPI server — bridges the React dashboard to the Study Robot orchestrator.
Runs in a background daemon thread launched by main.py on startup.

Endpoints:
  GET  /api/status              Live orchestrator state snapshot
  POST /api/session/start       Start a Pomodoro session
  POST /api/session/pause       Pause active session
  POST /api/session/resume      Resume paused session
  POST /api/session/stop        Stop session and persist to SQLite
  GET  /api/subjects            List all subjects
  POST /api/subjects            Create a new subject
  GET  /api/stats/subjects      Total seconds per subject (for bar chart)
  GET  /api/stats/sessions      Recent completed sessions
  GET  /api/stats/today         Today's totals
  GET  /api/rag/files           List uploaded documents
  POST /api/rag/upload          Upload a PDF (triggers background ingestion)
  DELETE /api/rag/files/{id}    Delete a document
  POST /api/rag/ask             Query the RAG system
  GET  /api/schedule            List schedule events for a week
  POST /api/schedule            Create a schedule event
  PUT  /api/schedule/{id}       Update a schedule event
  DELETE /api/schedule/{id}     Delete a schedule event
  WS   /ws/live                 Pushes live_state JSON every second
"""

import asyncio
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any

from robot_assistant.api import database, state_bridge

# ── Upload directory ─────────────────────────────────────────────────
from robot_assistant.paths import UPLOAD_DIR
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ── App setup ────────────────────────────────────────────────────────
app = FastAPI(title="Study Robot API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic models ──────────────────────────────────────────────────
class StartSessionRequest(BaseModel):
    subject: str
    duration_min: int = 25
    break_duration_min: int = 5
    color: str = "#3b82f6"


class SubjectCreate(BaseModel):
    name: str
    color: str = "#3b82f6"


class AskRequest(BaseModel):
    query: str


class ScheduleEventCreate(BaseModel):
    title: str
    subject_name: Optional[str] = None
    start_time: str   # ISO datetime
    end_time: str     # ISO datetime
    color: str = "#3b82f6"
    notes: str = ""


class ScheduleEventUpdate(BaseModel):
    title: Optional[str] = None
    subject_name: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    color: Optional[str] = None
    notes: Optional[str] = None


class DeviceVisionEvent(BaseModel):
    type: str
    confidence: float
    raw_state: Dict[str, Any]


class DeviceVoiceEvent(BaseModel):
    intent: str
    text: str
    confidence: float = 1.0


# ── Status ───────────────────────────────────────────────────────────
@app.get("/api/status")
def get_status():
    return state_bridge.get_snapshot()


# ── Session control ──────────────────────────────────────────────────
@app.post("/api/session/start")
def start_session(req: StartSessionRequest):
    orch = state_bridge.orchestrator
    if orch is None:
        raise HTTPException(503, "Orchestrator not ready")

    now_iso = datetime.now().isoformat()

    with database.get_connection() as conn:
        # Upsert subject (create if new, update color if existing)
        conn.execute(
            "INSERT OR IGNORE INTO subjects (name, color) VALUES (?, ?)",
            (req.subject, req.color),
        )
        conn.execute(
            "UPDATE subjects SET color = ? WHERE name = ?",
            (req.color, req.subject),
        )
        # Insert session record — duration will be filled on stop
        cursor = conn.execute(
            "INSERT INTO study_sessions (subject_name, start_time) VALUES (?, ?)",
            (req.subject, now_iso),
        )
        session_id = cursor.lastrowid
        conn.commit()

    # Tell orchestrator to start the Pomodoro timer
    orch.session_manager.start_pomodoro(
        req.duration_min,
        subject=req.subject,
        break_min=req.break_duration_min,
    )
    orch.session["active"] = True
    orch.session["start_time"] = __import__('time').time()

    state_bridge.update_many({
        "session_active": True,
        "subject": req.subject,
        "subject_color": req.color,
        "pomodoro_duration_min": req.duration_min,
        "break_duration_min": req.break_duration_min,
        "time_remaining_sec": req.duration_min * 60,
        "total_elapsed_sec": 0,
        "breaks_taken": 0,
        "is_break": False,
        "break_remaining_sec": 0,
        "session_id": session_id,
    })

    return {"ok": True, "session_id": session_id}


@app.post("/api/session/pause")
def pause_session():
    orch = state_bridge.orchestrator
    if orch:
        orch.session_manager.pause()
    state_bridge.update("session_active", False)
    return {"ok": True}


@app.post("/api/session/resume")
def resume_session():
    orch = state_bridge.orchestrator
    if orch:
        orch.session_manager.resume()
    state_bridge.update("session_active", True)
    return {"ok": True}


@app.post("/api/session/stop")
def stop_session():
    orch = state_bridge.orchestrator
    if orch is None:
        raise HTTPException(503, "Orchestrator not ready")

    snap = state_bridge.get_snapshot()
    session_id = snap.get("session_id")

    stats = orch.session_manager.get_stats()
    duration = stats["total_study_seconds"]
    breaks = stats["breaks_taken"]

    orch.session_manager.stop()
    orch.session["active"] = False

    if session_id:
        now_iso = datetime.now().isoformat()
        subject = snap.get("subject") or ""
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

    state_bridge.update_many({
        "session_active": False,
        "subject": None,
        "time_remaining_sec": 0,
        "total_elapsed_sec": 0,
        "breaks_taken": 0,
        "is_break": False,
        "break_remaining_sec": 0,
        "session_id": None,
    })

    return {"ok": True, "duration_seconds": duration}


# ── Subjects ─────────────────────────────────────────────────────────
@app.get("/api/subjects")
def get_subjects():
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, color, total_seconds FROM subjects ORDER BY name"
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/subjects", status_code=201)
def create_subject(req: SubjectCreate):
    with database.get_connection() as conn:
        try:
            conn.execute(
                "INSERT INTO subjects (name, color) VALUES (?, ?)",
                (req.name, req.color),
            )
            conn.commit()
        except Exception:
            raise HTTPException(409, "Subject already exists")
    return {"ok": True}


# ── Stats ─────────────────────────────────────────────────────────────
@app.get("/api/stats/subjects")
def stats_subjects():
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT name, color, total_seconds FROM subjects ORDER BY total_seconds DESC"
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/stats/sessions")
def stats_sessions(limit: int = 30):
    with database.get_connection() as conn:
        rows = conn.execute(
            """SELECT id, subject_name, start_time, end_time,
                      duration_seconds, breaks_taken, avg_fatigue_score
               FROM study_sessions
               WHERE end_time IS NOT NULL
               ORDER BY start_time DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/stats/today")
def stats_today():
    today = date.today().isoformat()
    with database.get_connection() as conn:
        row = conn.execute(
            """SELECT
                 COALESCE(SUM(duration_seconds), 0)  AS total_seconds,
                 COALESCE(SUM(breaks_taken), 0)       AS total_breaks,
                 COUNT(*)                              AS sessions_count
               FROM study_sessions
               WHERE start_time LIKE ? AND end_time IS NOT NULL""",
            (f"{today}%",),
        ).fetchone()
    return dict(row) if row else {"total_seconds": 0, "total_breaks": 0, "sessions_count": 0}


@app.get("/api/stats/weekly")
def stats_weekly():
    """Return daily study totals for the current week (Mon-Sun)."""
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)

    result = []
    for i in range(7):
        day = monday + timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        day_label = day.strftime("%a")  # Mon, Tue, ...

        with database.get_connection() as conn:
            row = conn.execute(
                """SELECT
                     COALESCE(SUM(duration_seconds), 0) AS total_seconds,
                     COUNT(*) AS sessions_count
                   FROM study_sessions
                   WHERE start_time LIKE ? AND end_time IS NOT NULL""",
                (f"{day_str}%",),
            ).fetchone()

        result.append({
            "day": day_label,
            "date": day_str,
            "total_seconds": row["total_seconds"] if row else 0,
            "sessions_count": row["sessions_count"] if row else 0,
        })
    return result


# ── Planner ───────────────────────────────────────────────────────────
class PlannerSubject(BaseModel):
    name: str
    volume: float = 0
    td: float = 0
    niveau: int = 5
    exam_date: Optional[str] = None

class PlannerGenerateRequest(BaseModel):
    subjects: List[PlannerSubject]
    start_date: str
    end_date: str
    daily_hours: float

class PlannerProgressRequest(BaseModel):
    subject: str
    hours_done: float

# In-memory progress for simplicity matching test.py
# (Could also be pushed to database.py later)
planner_state = {
    'scored': None,
    'schedule': None,
    'progress': {}
}

@app.post("/api/planner/generate")
def generate_plan(req: PlannerGenerateRequest):
    """Generate a smart study plan using the deterministic algorithm."""
    from robot_assistant.planner.planner import run_algorithm

    subj_dicts = [s.dict() for s in req.subjects]
    scored, schedule = run_algorithm(
        start_str=req.start_date,
        end_str=req.end_date,
        daily_hours=req.daily_hours,
        subjects=subj_dicts,
    )
    
    planner_state['scored'] = scored
    planner_state['schedule'] = schedule
    planner_state['progress'] = {s['name']: 0.0 for s in subj_dicts}
    
    return {"scored": scored, "schedule": schedule}

@app.post("/api/planner/progress")
def update_planner_progress(req: PlannerProgressRequest):
    """Update progress for a specific subject in the active plan."""
    from robot_assistant.planner.planner import build_stats
    if planner_state['scored'] is None:
        raise HTTPException(status_code=400, detail="No active plan generated")
    
    planner_state['progress'][req.subject] = req.hours_done
    return build_stats(planner_state['scored'], planner_state['progress'])

@app.get("/api/planner/stats")
def get_planner_stats():
    """Retrieve planner progress stats and generated messages."""
    from robot_assistant.planner.planner import build_stats
    if planner_state['scored'] is None:
        raise HTTPException(status_code=400, detail="No active plan generated")
        
    return build_stats(planner_state['scored'], planner_state['progress'])

# ── RAG documents ─────────────────────────────────────────────────────
@app.get("/api/rag/files")
def list_files():
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, filename, size, upload_date FROM rag_documents ORDER BY upload_date DESC"
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/rag/upload")
async def upload_file(file: UploadFile = File(...)):
    content = await file.read()
    dest = UPLOAD_DIR / file.filename
    dest.write_bytes(content)

    now_iso = datetime.now().isoformat()
    with database.get_connection() as conn:
        conn.execute(
            "INSERT INTO rag_documents (name, filename, size, upload_date) VALUES (?, ?, ?, ?)",
            (file.filename, file.filename, len(content), now_iso),
        )
        conn.commit()

    # Trigger background RAG ingestion
    threading.Thread(target=_ingest_document, args=(dest,), daemon=True).start()

    return {"ok": True, "filename": file.filename, "size": len(content)}


def _ingest_document(path: Path):
    """Chunk and embed an uploaded document into ChromaDB (runs in background thread)."""
    try:
        from robot_assistant.rag.utils import (
            add_data_to_chromadb,
            chunk_text_with_metadata,
            extract_text_from_pdf,
            get_model,
            ChunkManager,
        )
        text, page_mapping = extract_text_from_pdf(str(path))
        chunks, chunk_manager = chunk_text_with_metadata(text, page_mapping)
        model = get_model()
        add_data_to_chromadb(path.name, chunk_manager, model)
        print(f"[RAG] ✓ Ingested: {path.name}")
    except Exception as e:
        print(f"[RAG] ✗ Ingestion error for {path.name}: {e}")


@app.delete("/api/rag/files/{doc_id}")
def delete_file(doc_id: int):
    with database.get_connection() as conn:
        row = conn.execute(
            "SELECT filename FROM rag_documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        conn.execute("DELETE FROM rag_documents WHERE id = ?", (doc_id,))
        conn.commit()

    dest = UPLOAD_DIR / row["filename"]
    if dest.exists():
        dest.unlink()
    return {"ok": True}


@app.post("/api/rag/ask")
def ask_rag(req: AskRequest):
    if not req.query.strip():
        raise HTTPException(400, "Query cannot be empty")
    try:
        from robot_assistant.rag.rag import run_rag_pipeline
        result = run_rag_pipeline(req.query)
        if "error" in result:
            raise HTTPException(500, result["error"])
        return {
            "answer": result.get("answer", "Sorry, no answer found."),
            "sources": result.get("sources", []),
            "retrieved_chunks_count": result.get("retrieved_chunks_count", 0),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))


# ── Schedule ──────────────────────────────────────────────────────────
@app.get("/api/schedule")
def get_schedule(week_start: Optional[str] = None):
    """Return events for the week starting at week_start (Monday ISO date).
    If omitted, returns events for the current week."""
    if week_start:
        start = datetime.fromisoformat(week_start)
    else:
        today = datetime.now()
        start = today - timedelta(days=today.weekday())  # Monday
    start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=7)

    with database.get_connection() as conn:
        rows = conn.execute(
            """SELECT id, title, subject_name, start_time, end_time, color, notes
               FROM schedule_events
               WHERE start_time >= ? AND start_time < ?
               ORDER BY start_time""",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/schedule", status_code=201)
def create_schedule_event(req: ScheduleEventCreate):
    with database.get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO schedule_events (title, subject_name, start_time, end_time, color, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (req.title, req.subject_name, req.start_time, req.end_time, req.color, req.notes),
        )
        conn.commit()
        event_id = cursor.lastrowid
    return {"ok": True, "id": event_id}


@app.put("/api/schedule/{event_id}")
def update_schedule_event(event_id: int, req: ScheduleEventUpdate):
    with database.get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM schedule_events WHERE id = ?", (event_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(404, "Event not found")

        updates = {}
        if req.title is not None:
            updates["title"] = req.title
        if req.subject_name is not None:
            updates["subject_name"] = req.subject_name
        if req.start_time is not None:
            updates["start_time"] = req.start_time
        if req.end_time is not None:
            updates["end_time"] = req.end_time
        if req.color is not None:
            updates["color"] = req.color
        if req.notes is not None:
            updates["notes"] = req.notes

        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            values = list(updates.values()) + [event_id]
            conn.execute(f"UPDATE schedule_events SET {set_clause} WHERE id = ?", values)
            conn.commit()

    return {"ok": True}


@app.delete("/api/schedule/{event_id}")
def delete_schedule_event(event_id: int):
    with database.get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM schedule_events WHERE id = ?", (event_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(404, "Event not found")
        conn.execute("DELETE FROM schedule_events WHERE id = ?", (event_id,))
        conn.commit()
    return {"ok": True}


# ── WebSocket live feed ───────────────────────────────────────────────
_ws_clients: list[WebSocket] = []


@app.websocket("/ws/live")
async def websocket_live(ws: WebSocket):
    await ws.accept()
    _ws_clients.append(ws)
    try:
        while True:
            snap = state_bridge.get_snapshot()

            # Sync timer from robot_assistant.session_manager so the countdown is accurate
            orch = state_bridge.orchestrator
            if orch and (snap.get("session_active") or snap.get("is_break")):
                s = orch.session_manager.get_stats()
                state_bridge.update_many({
                    "time_remaining_sec": max(0, s["time_remaining"]),
                    "total_elapsed_sec": s["total_study_seconds"],
                    "breaks_taken": s["breaks_taken"],
                    "is_break": s["is_break"],
                    "break_remaining_sec": max(0, s["break_remaining"]),
                    "fatigue_level": orch.session.get("fatigue_level", "None"),
                    "current_state": orch.session.get("current_state", "normal"),
                })
                snap = state_bridge.get_snapshot()

            await ws.send_json(snap)
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        _ws_clients.remove(ws)


# ── Device WebSockets & Endpoints (Raspberry Pi) ──────────────────────
_pi_ws_clients: list[WebSocket] = []

@app.websocket("/ws/pi_device")
async def websocket_pi_device(ws: WebSocket):
    """WebSocket specifically for the Raspberry Pi to receive TTS commands."""
    await ws.accept()
    _pi_ws_clients.append(ws)
    try:
        while True:
            # Keep connection alive
            await ws.receive_text()
    except WebSocketDisconnect:
        _pi_ws_clients.remove(ws)

_tts_queue_from_orch = __import__('queue').Queue()

def broadcast_tts(text: str):
    """Called by Orchestrator to broadcast speech to the Pi."""
    _tts_queue_from_orch.put(text)

@app.on_event("startup")
async def startup_event():
    import asyncio
    async def drain_tts_queue():
        while True:
            try:
                # get_nowait to not block the event loop, then sleep
                text = _tts_queue_from_orch.get_nowait()
                for ws in _pi_ws_clients:
                    try:
                        await ws.send_json({"action": "speak", "text": text})
                    except Exception:
                        pass
                _tts_queue_from_orch.task_done()
            except __import__('queue').Empty:
                await asyncio.sleep(0.1)

    asyncio.create_task(drain_tts_queue())

@app.post("/api/device/vision")
def receive_vision_event(req: DeviceVisionEvent):
    """Receive vision events from Raspberry Pi."""
    orch = state_bridge.orchestrator
    if orch:
        orch.vision_events.put(req.model_dump())
    return {"ok": True}

@app.post("/api/device/voice")
def receive_voice_event(req: DeviceVoiceEvent):
    """Receive voice intents from Raspberry Pi."""
    orch = state_bridge.orchestrator
    if orch:
        orch.voice_commands.put(req.model_dump())
    return {"ok": True}


# ── Entry points ──────────────────────────────────────────────────────
def start():
    """Called from main.py in a background daemon thread."""
    database.init_db()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")


if __name__ == "__main__":
    database.init_db()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
