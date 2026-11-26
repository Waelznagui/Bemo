# Study Robot — Technical Report

**Project Title:** Intelligent Study Assistant Robot with Real-Time Vision, Voice Control, and AI-Powered Knowledge Retrieval

**Project Type:** PFA (Projet de Fin d'Année)

---

## 1. Project Overview

The **Study Robot** is an AI-powered desktop productivity system that monitors a student's study session in real time through computer vision, responds to voice commands, and provides intelligent document-based Q&A. The system combines four major subsystems into a unified orchestrator:

1. **Vision Pipeline** — Real-time face detection, identity recognition, fatigue tracking, and distraction detection via webcam
2. **Voice Pipeline** — Speech-to-text transcription, intent classification, and text-to-speech feedback
3. **RAG (Retrieval-Augmented Generation)** — Document ingestion, chunked embedding, semantic search, and LLM-powered Q&A
4. **Dashboard** — React-based web interface for session control, analytics, scheduling, and study planning

The system runs as a single Python process (`main.py`) that launches a FastAPI backend, a vision worker thread, and a voice listener thread. The React dashboard connects to this backend via REST API and WebSocket for live state updates.

---

## 2. System Architecture

```mermaid
graph TB
    subgraph "Frontend (React + Vite)"
        UI[Dashboard UI]
        WS[WebSocket Client]
        REST[REST API Client]
    end

    subgraph "Backend (FastAPI)"
        API[REST Endpoints]
        WSS[WebSocket /ws/live]
        SB[State Bridge]
        DB[(SQLite DB)]
    end

    subgraph "Orchestrator (main.py)"
        ORCH[StudyRobotOrchestrator]
        SM[SessionManager]
        DISP[CommandDispatcher]
    end

    subgraph "Vision Pipeline"
        CAM[Camera Capture]
        FD[Face Detector]
        FR[Face Recognizer]
        FAT[Fatigue Detector]
        DIST[Distraction Detector]
        VSM[Vision State Manager]
        EVT[Event Emitter]
    end

    subgraph "Voice Pipeline"
        STT[Vosk STT]
        IC[Intent Classifier]
        TTS[edge-tts TTS]
    end

    subgraph "RAG System"
        INGEST[PDF Ingestion]
        CHUNK[Text Chunker]
        EMBED[Embeddings]
        CHROMA[(ChromaDB)]
        RETR[Retriever]
        GEMINI[Gemini LLM]
    end

    UI --> REST --> API
    UI --> WS --> WSS --> SB
    API --> DB
    API --> SB
    ORCH --> SM
    ORCH --> DISP
    ORCH --> SB
    CAM --> FD --> FR --> FAT --> DIST --> VSM --> EVT --> ORCH
    STT --> IC --> DISP
    DISP --> TTS
    DISP --> ORCH
    INGEST --> CHUNK --> EMBED --> CHROMA
    CHROMA --> RETR --> GEMINI
```

---

## 3. Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend Runtime** | Python 3.12 | Core orchestration, all AI pipelines |
| **Web Framework** | FastAPI + Uvicorn | REST API + WebSocket server |
| **Database** | SQLite (WAL mode) | Session persistence, subjects, schedule events |
| **Frontend** | React 19 + TypeScript | Dashboard SPA |
| **Build Tool** | Vite 6 | Frontend dev server with HMR + API proxy |
| **Styling** | Tailwind CSS 4 + CSS Variables | Theme system (dark/light mode) |
| **Charts** | Recharts | Stats visualizations (area/bar charts) |
| **Animations** | Motion (Framer Motion) | Page transitions, micro-interactions |
| **Icons** | Lucide React | Consistent icon set |
| **Face Detection** | MediaPipe Face Landmarker | 468-point face mesh extraction |
| **Face Recognition** | DeepFace (ArcFace model) | Identity verification against enrolled faces |
| **Fatigue Detection** | Custom MediaPipe + EAR/MAR | Eye Aspect Ratio & Mouth Aspect Ratio analysis |
| **Distraction Detection** | Head pose estimation | Yaw/pitch angle thresholds |
| **Speech-to-Text** | Vosk (offline) | Local STT with `vosk-model-small-en-us-0.15` |
| **Intent Classification** | llama.cpp (local LLM) | Classifies voice input into actionable intents |
| **Text-to-Speech** | edge-tts (Microsoft) | Natural neural voice synthesis |
| **Document Embeddings** | Google Gemini API | Text embedding for semantic search |
| **Vector Store** | ChromaDB | Vector similarity search for RAG retrieval |
| **LLM (RAG)** | Google Gemini | Document-grounded Q&A generation |
| **LLM (Proactive)** | Groq (Llama 3.1 8B) | Real-time fatigue/distraction interventions |
| **LLM (Planner)** | Groq (Llama 3.1 8B) | Smart study plan generation |

---

## 4. Module-by-Module Breakdown

### 4.1 Vision Pipeline (`vision/`)

The vision system runs in a dedicated daemon thread, processing webcam frames through a sequential detector chain:

**Files:**
| File | Role |
|------|------|
| `camera_capture.py` | OpenCV webcam acquisition (640×480, 30fps) |
| `face_detector.py` | MediaPipe Face Landmarker — detects face presence + 468 landmarks |
| `face_recognizer.py` | DeepFace ArcFace — compares detected face against enrolled face database (`faces_db/`) |
| `fatigue_detector.py` | Computes **EAR** (Eye Aspect Ratio) and **MAR** (Mouth Aspect Ratio) from landmarks; tracks sustained blink/yawn patterns over a sliding window |
| `distraction_detector.py` | Estimates head pose (yaw/pitch) from landmark geometry; triggers "distracted" when head turns away beyond threshold |
| `vision_state_manager.py` | Aggregates detector outputs into a unified state dict with temporal smoothing |
| `event_emitter.py` | Converts state changes into structured events pushed to the orchestrator's queue |

**Data Flow:**
```
Camera Frame → Face Detected? → Landmarks Extracted
    → Identity Verified (DeepFace) 
    → EAR/MAR Computed → Fatigue Level (None/Low/High)
    → Head Pose Computed → Distracted? (yes/no)
    → State Manager → Event Emitter → Orchestrator Queue
```

**Fatigue Algorithm:**
- EAR (Eye Aspect Ratio) = `(p2-p6 + p3-p5) / (2 * p1-p4)` using landmark indices
- When EAR < 0.25 for sustained period → fatigue detected
- MAR tracks yawning as a secondary fatigue signal
- Confidence score combines both metrics with temporal weighting

---

### 4.2 Voice Pipeline (`voice/`)

The voice system converts speech to text, classifies intent, and dispatches commands.

**Files:**
| File | Role |
|------|------|
| `stt/vosk_stt.py` | Offline STT using Vosk with `vosk-model-small-en-us-0.15` (40MB model) |
| `intent/intent_classifier.py` | Wraps LLM classifier, returns `IntentClassificationResult` |
| `intent/llm_classifier.py` | Local llama.cpp-based intent classification |
| `action/dispatcher.py` | Routes intents to handlers: start/stop/pause/resume session, RAG query |
| `tts/engine.py` | Microsoft edge-tts via subprocess (neural voice synthesis) |
| `main.py` | `VoiceListener` — orchestrates STT → keyword pre-routing → intent classification |

**Intent Flow:**
```
Microphone → Vosk STT → Raw Text
    → Keyword Pre-Routing (deterministic):
        "stop/end/finish" → STOP_SESSION
        "pause/hold"      → PAUSE_SESSION
        "resume/continue"  → RESUME_SESSION
        "start session"    → START_SESSION
    → (if no keyword match) → LLM Intent Classifier
    → CommandDispatcher → Action Handler → TTS Response
```

**Key Design Decision — Keyword Pre-Routing:**
Critical session commands (stop, pause, resume) use deterministic keyword matching **before** the ML classifier. This ensures 100% reliability for safety-critical operations, even if the LLM classifier is uncertain or slow.

---

### 4.3 RAG System (`rag/`)

The RAG (Retrieval-Augmented Generation) system enables document-grounded Q&A.

**Files:**
| File | Role |
|------|------|
| `rag.py` | Main `RAGSystem` class — orchestrates ingestion + retrieval + generation |
| `utils.py` | PDF extraction, text chunking with metadata, ChromaDB operations, hybrid search |
| `config.py` | API keys, model configuration, paths |

**Pipeline:**
```
1. INGESTION:
   PDF Upload → Text Extraction (PyMuPDF) → Chunking (512 tokens, 64 overlap)
       → Metadata (page number, position) → Embedding (Gemini) → ChromaDB Store

2. RETRIEVAL:
   User Query → Query Rewriting (Gemini) → Hybrid Search:
       a. Semantic: ChromaDB cosine similarity (top-K)
       b. Keyword: BM25-style matching
       → Re-ranking by combined score

3. GENERATION:
   Top Chunks + Query → Gemini LLM → Cited Answer with [Page N] references
```

**Hybrid Search Strategy:**
The system combines vector similarity (semantic understanding) with keyword matching (exact term presence) to improve retrieval quality. Results are re-ranked by a weighted combination score.

---

### 4.4 Session Manager (`session_manager.py`)

Manages Pomodoro timer state with automatic break transitions.

**States:**
```
IDLE → STUDYING → POMODORO_COMPLETE → BREAK → BREAK_COMPLETE → IDLE
         ↑_____________________________↓ (auto-transition)
```

**Features:**
- Configurable study duration (5-120 min) and break duration (1-15 min)
- `update_tick()` called every second from the main loop; returns state transition events
- Tracks `total_elapsed_sec`, `time_remaining_sec`, `is_break`, `break_remaining_sec`
- `get_stats()` provides a snapshot for the API state bridge

---

### 4.5 State Bridge (`api/state_bridge.py`)

The **single source of truth** for live UI reactivity. A shared Python dictionary that any module can write to and the WebSocket broadcasts every 500ms.

**Live State Fields:**
```python
{
    "session_active": bool,
    "session_id": int | None,
    "subject": str,
    "total_elapsed_sec": float,
    "time_remaining_sec": float,
    "pomodoro_duration_min": int,
    "fatigue_level": str,       # "None" | "Low" | "High"
    "fatigue_score": float,     # 0.0 - 1.0
    "current_state": str,       # "normal" | "fatigued" | "distracted"
    "breaks_taken": int,
    "is_break": bool,
    "break_remaining_sec": float,
    "break_duration_min": int,
}
```

---

### 4.6 API Server (`api/server.py`)

FastAPI application serving REST endpoints and a WebSocket feed.

**Endpoints:**

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/status` | Current state snapshot |
| `POST` | `/api/session/start` | Start a study session |
| `POST` | `/api/session/stop` | Stop the active session |
| `POST` | `/api/session/pause` | Pause the timer |
| `POST` | `/api/session/resume` | Resume / skip break |
| `GET` | `/api/subjects` | List all subjects |
| `POST` | `/api/subjects` | Create a new subject |
| `GET` | `/api/stats/subjects` | Time totals per subject |
| `GET` | `/api/stats/sessions` | Recent session history |
| `GET` | `/api/stats/today` | Today's aggregate stats |
| `GET` | `/api/stats/weekly` | Daily totals for current week |
| `POST` | `/api/planner/generate` | Generate smart study plan (LLM) |
| `GET` | `/api/schedule` | List schedule events |
| `POST` | `/api/schedule` | Create schedule event |
| `PUT` | `/api/schedule/{id}` | Update schedule event |
| `DELETE` | `/api/schedule/{id}` | Delete schedule event |
| `GET` | `/api/rag/files` | List uploaded documents |
| `POST` | `/api/rag/upload` | Upload a document |
| `DELETE` | `/api/rag/files/{id}` | Delete a document |
| `POST` | `/api/rag/ask` | Ask a question (RAG) |
| `WS` | `/ws/live` | Real-time state stream (500ms) |

---

### 4.7 Database Schema (`api/database.py`)

SQLite with WAL mode for concurrent read/write access.

**Tables:**

```sql
CREATE TABLE subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    color TEXT DEFAULT '#6366f1',
    total_seconds REAL DEFAULT 0
);

CREATE TABLE study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_name TEXT NOT NULL,
    start_time TEXT NOT NULL,    -- ISO 8601
    end_time TEXT,
    duration_seconds REAL DEFAULT 0,
    breaks_taken INTEGER DEFAULT 0,
    avg_fatigue_score REAL DEFAULT 0,
    avg_concentration REAL DEFAULT 0
);

CREATE TABLE schedule_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    subject_name TEXT,
    start_time TEXT NOT NULL,    -- ISO 8601
    end_time TEXT NOT NULL,
    color TEXT DEFAULT '#6366f1',
    notes TEXT DEFAULT ''
);
```

---

### 4.8 Dashboard (`dashbord/`)

React 19 SPA built with Vite and TypeScript.

**Pages:**
| Page | Description |
|------|-------------|
| **Home** | Session control: subject selector, Pomodoro timer ring, break controls, live KPIs |
| **Stats** | Charts: weekly study area chart, time-per-subject bar chart, recent sessions list |
| **Planner** | Add subjects with priority (urgent/medium/low) → AI generates optimized schedule |
| **Schedule** | Google Calendar-style week view with event CRUD |
| **Knowledge** | Document upload + ChatGPT-style RAG Q&A interface |

**Key Components:**
- `Shell.tsx` — Navigation sidebar with theme toggle (dark/light, persisted in localStorage)
- `useLiveState.ts` — WebSocket hook for real-time state from the backend
- `api.ts` — Centralized API service layer

---

### 4.9 Smart Planner (`planner/`)

AI-powered study schedule generator.

**Input:** List of subjects with time goals and priority levels (low/medium/urgent)

**Processing:** Groq LLM (Llama 3.1 8B) generates a day-by-day schedule following rules:
- Urgent subjects → morning slots, daily repetition, longer blocks (45-50 min)
- Medium subjects → every 2-3 days, standard blocks (30 min)
- Low priority → grouped, less frequent, shorter blocks (25 min)
- Max 6 hours/day with Pomodoro-friendly time blocks

**Output:** Structured JSON with per-day blocks, focus areas, and study tips

---

## 5. Data Flow — Complete Lifecycle

### 5.1 Starting a Study Session

```
User clicks "Start" on Dashboard
    → POST /api/session/start {subject, duration, break_min}
    → Server: INSERT INTO study_sessions → session_id
    → state_bridge.update({session_active: true, session_id, subject, ...})
    → SessionManager.start_pomodoro(duration, break_min)
    → WebSocket broadcasts new state → Dashboard ring starts counting down
    → TTS: "Session started"
```

### 5.2 During a Session (per second)

```
Main Loop (every 1s):
    1. SessionManager.update_tick()
        → Decrements time_remaining_sec
        → If time hits 0 → returns "POMODORO_COMPLETE"
        → Auto-starts break countdown
    2. state_bridge.update(time_remaining, elapsed, break_state)
    3. WebSocket broadcasts → Dashboard ring updates live
    4. Vision events processed:
        → Fatigue? → update state_bridge.fatigue_level
        → Distraction? → update state_bridge.current_state
    5. check_proactive_interventions() (every 30s):
        → Distracted > 15s? → LLM generates refocus reminder → TTS speaks
        → Fatigued > 60s & studied > 20min? → LLM suggests break → TTS speaks
```

### 5.3 Voice Command Processing

```
Microphone audio → Vosk STT → text
    → Keyword pre-routing: "stop" → STOP_SESSION (100% reliable)
    → (or) LLM classifier → intent + confidence
    → CommandDispatcher.dispatch(intent, text)
        → _handle_stop() → SessionManager.stop() → DB persist → state_bridge reset
        → _handle_rag() → RAGSystem.answer_question() → TTS speaks answer
```

### 5.4 RAG Query

```
User types question in Knowledge page
    → POST /api/rag/ask {query}
    → Query rewriting (Gemini)
    → Hybrid search: ChromaDB vectors + keyword matching
    → Top-K chunks retrieved with page metadata
    → Gemini generates cited answer
    → Response: {answer, sources: [{page, similarity_score}]}
```

---

## 6. Proactive Intervention System

The system autonomously intervenes when it detects student disengagement:

| Scenario | Detection | Threshold | Response |
|----------|-----------|-----------|----------|
| **Phone/looking away** | Head pose yaw/pitch | > 15 seconds distracted, 60s cooldown | Firm refocus reminder via TTS |
| **Sustained fatigue** | EAR + MAR below threshold | > 60 seconds of high fatigue AND > 20 min studying | Gentle break suggestion via TTS |
| **Pomodoro complete** | Timer reaches 0 | Automatic | Break announcement, auto-start break countdown |
| **Break complete** | Break timer reaches 0 | Automatic | Return-to-study announcement |

All proactive messages are generated by Groq LLM with strict prompt engineering to ensure:
- Distraction → never suggests a break (force refocus)
- Fatigue → may suggest a break only after 20+ min of studying
- Short sessions (< 20 min) → always encourages continuing

---

## 7. Concurrency Model

```
Main Thread (main_loop):
    └── Tick loop: SessionManager, state_bridge, proactive checks

Thread: api-server (daemon)
    └── Uvicorn → FastAPI → REST + WebSocket

Thread: voice-loop (daemon)
    └── Vosk STT → blocking listen → Queue

Thread: vision-loop (daemon)
    └── Camera → Detectors → Event Emitter → Queue

Thread: tts-worker (daemon)
    └── Consumes TTS queue → edge-tts subprocess → pygame playback
```

All inter-thread communication uses Python `queue.Queue` for thread safety. The `state_bridge` dictionary is the shared state contract between the orchestrator and the API server.

---

## 8. Key Technical Decisions

| Decision | Rationale |
|----------|-----------|
| **Vosk over cloud STT** | Offline, no latency, no API costs, works without internet |
| **Keyword pre-routing before ML classifier** | Guarantees 100% reliability for critical commands (stop/pause) |
| **edge-tts via subprocess** | Eliminates `RuntimeError: cannot schedule new futures after shutdown` caused by edge_tts async internals |
| **SQLite WAL mode** | Allows concurrent reads (WebSocket) and writes (session updates) without locking |
| **State bridge pattern** | Single source of truth avoids race conditions between vision, voice, and API threads |
| **Hybrid RAG search** | Combines semantic similarity with keyword matching for better document retrieval |
| **CSS variables for theming** | Single codebase supports dark/light mode with smooth transitions |

---

## 9. Project Structure

```
PFA/
├── main.py                    # Orchestrator — launches all subsystems
├── session_manager.py         # Pomodoro timer with break support
├── study.db                   # SQLite database
├── requirements.txt           # Python dependencies
│
├── api/                       # FastAPI backend
│   ├── server.py              # REST endpoints + WebSocket
│   ├── database.py            # SQLite schema + connections
│   └── state_bridge.py        # Shared live state
│
├── vision/                    # Computer vision pipeline
│   ├── vision_loop.py         # Main pipeline orchestrator
│   ├── camera_capture.py      # Webcam acquisition
│   ├── face_detector.py       # MediaPipe face detection
│   ├── face_recognizer.py     # DeepFace identity verification
│   ├── fatigue_detector.py    # EAR/MAR fatigue analysis
│   ├── distraction_detector.py # Head pose distraction detection
│   ├── vision_state_manager.py # State aggregation
│   └── event_emitter.py       # Structured event generation
│
├── voice/                     # Voice interaction pipeline
│   ├── main.py                # VoiceListener (STT → classification)
│   ├── stt/vosk_stt.py        # Offline speech-to-text (Vosk)
│   ├── intent/                # Intent classification (LLM)
│   ├── action/dispatcher.py   # Command routing + execution
│   └── tts/engine.py          # Text-to-speech (edge-tts)
│
├── rag/                       # Document Q&A system
│   ├── rag.py                 # RAGSystem class
│   ├── utils.py               # PDF extraction, chunking, search
│   └── config.py              # API keys, model config
│
├── planner/                   # Smart study planner
│   └── planner.py             # LLM-based schedule generation
│
└── dashbord/                  # React frontend
    ├── src/
    │   ├── App.tsx             # Root component + routing
    │   ├── index.css           # Theme system (CSS variables)
    │   ├── components/
    │   │   └── layout/Shell.tsx # Navigation sidebar
    │   ├── pages/
    │   │   ├── Dashboard.tsx   # Session control + timer
    │   │   ├── StatsPage.tsx   # Analytics charts
    │   │   ├── PlannerPage.tsx # Smart study planner
    │   │   ├── SchedulePage.tsx # Calendar week view
    │   │   └── RAGPage.tsx     # Document Q&A chat
    │   ├── hooks/useLiveState.ts # WebSocket state hook
    │   ├── services/api.ts     # REST API client
    │   └── types.ts            # TypeScript interfaces
    └── vite.config.ts          # Build config + API proxy
```

---

## 10. How to Run

```bash
# 1. Backend
cd PFA
pip install -r requirements.txt
python main.py

# 2. Frontend (separate terminal)
cd PFA/dashbord
npm install
npm run dev

# 3. Open http://localhost:3000
```

**Required Environment Variables:**
- `GROQ_API_KEY` — for proactive interventions and planner
- `GEMINI_API_KEY` — for RAG embeddings and Q&A generation

---

## 11. Future Improvements

1. **Natural Language Commands** — Extract entities from voice (e.g., "Study calculus for 45 minutes")
2. **Focus Score Analytics** — Historical concentration scoring based on fatigue event frequency
3. **Multi-user Support** — Face recognition-based session profiles
4. **Mobile Companion App** — Push notifications for study reminders
5. **Production Deployment** — Docker containerization with Nginx reverse proxy
