# Study Robot Project Overview

This document provides a comprehensive breakdown of the Study Robot architecture, outlining how data flows between the physical robot's sensors, the AI processing units, the backend database, and the user-facing React dashboard.

## 1. High-Level Architecture

The system consists of three main layers that run concurrently and communicate in real-time:

1. **The Physical/AI Layer (Orchestrator)**: Written in Python (`main.py`). It manages background threads for Vision (camera/fatigue detection), Voice (speech-to-text, intent classification), RAG (document retrieval), and TTS (speech synthesis).
2. **The Backend API Layer (FastAPI & SQLite)**: Runs alongside the Orchestrator in a daemon thread (`api/server.py`). It handles REST API requests, persists session data to a local SQLite database, and pushes live state updates to the frontend via WebSockets.
3. **The Frontend Dashboard (React & Vite)**: A reactive UI (`dashbord/`) that allows the user to control study sessions, view real-time KPIs (fatigue, concentration), manage RAG documents, and chat with the AI.

---

## 2. Core Modules & Responsibilities

### `main.py` (The Orchestrator)
The central nervous system of the robot. 
- **Threads:** It launches independent threads for `voice_loop`, `vision_loop`, `_tts_worker`, and the `api-server`.
- **Event Handling:** It listens to queues (`voice_commands` and `vision_events`). When an event occurs, it updates the `session_manager` and writes the new state into the `state_bridge`.
- **Proactive Interventions (`check_proactive_interventions`)**: Evaluates the user's focus state. 
  - **Distraction**: If the user is on their phone or looking away for >15s, it generates a firm reminder to refocus.
  - **Fatigue**: If the user studies for >20 mins and shows high fatigue continuously, it recommends a break.
- **LLM Engine**: Uses the Groq API (`llama-3.1-8b-instant`) to generate context-aware, conversational responses.

### `api/state_bridge.py`
An in-memory dictionary protected by a threading lock. It acts as the bridge between the Orchestrator (which writes live sensor data like `fatigue_level` and `time_remaining_sec` here) and the FastAPI server (which reads it to stream via WebSockets). This ensures zero HTTP overhead between the core AI loop and the backend server.

### `api/server.py` & `api/database.py` (FastAPI + SQLite)
- **Database**: Stores three primary tables: `subjects`, `study_sessions` (tracks duration, breaks, average fatigue), and `rag_documents`.
- **REST Endpoints**: `/api/session/start`, `/api/stats/today`, `/api/rag/upload`, etc.
- **WebSocket Feed (`/ws/live`)**: Broadcasts the `state_bridge` snapshot every 1 second to connected dashboard clients to power the real-time Pomodoro timer and fatigue gauges.

### `dashbord/src/` (React Frontend)
- **`Dashboard.tsx`**: The control center. It lets the user pick a subject, set a Pomodoro duration, and start a session. It visualizes the live WebSocket feed (Pomodoro ring, fatigue bar) and displays SQLite data (time-per-subject charts, recent sessions).
- **`RAGPage.tsx`**: A NotebookLM-style interface. Users can drag-and-drop PDFs/Markdown files to index them into ChromaDB, and use a chat interface to ask questions about those documents (which returns answers + source citations).

---

## 3. How Data Flows

### A. Live Session Monitoring (Vision → Dashboard)
1. **Camera Input**: The `VisionPipeline` (in a background thread) captures webcam frames.
2. **Analysis**: It uses Mediapipe/DeepFace to calculate a fatigue score and determine if the user is `focused`, `fatigued`, or `distracted`.
3. **Queueing**: The vision thread puts this event into `orchestrator.vision_events`.
4. **Processing**: The Orchestrator pops the event, updates its internal fatigue/distraction timers, and writes the new status to `state_bridge.live_state`.
5. **Broadcasting**: `api/server.py` reads `live_state` and pushes it over the `/ws/live` WebSocket connection.
6. **UI Render**: The React `useLiveState` hook receives the WebSocket message and instantly updates the Fatigue Bar and Concentration Badge on the Dashboard.

### B. Voice Command Execution (Voice → Action)
1. **Microphone**: `VoiceListener` records audio and uses Vosk for local, offline Speech-to-Text.
2. **Intent Classification**: The text is sent to a HuggingFace model which classifies the intent (e.g., `START_SESSION`, `ASK_RAG`).
3. **Dispatch**: The event is placed in `orchestrator.voice_commands`. The Orchestrator passes it to `CommandDispatcher` (`voice/action/dispatcher.py`).
4. **Execution**: The Dispatcher executes the action (e.g., pausing the Pomodoro timer).
5. **Speech Response**: The Dispatcher calls `self.orch._speak()`, which places the response text onto the `_tts_queue`.
6. **Text-to-Speech**: The isolated `_tts_worker` thread pops the text and converts it to audio using `edge-tts`.

### C. RAG Document Ingestion & Querying
1. **Upload**: User drags a PDF into `RAGPage.tsx`. The file is sent via `POST /api/rag/upload`.
2. **Ingestion Thread**: The FastAPI server saves the file and spawns a background thread to extract text, chunk it, generate embeddings using `intfloat/multilingual-e5-small`, and save them into the local ChromaDB vector database.
3. **Query**: User types a question in the UI chat. React calls `POST /api/rag/ask`.
4. **Retrieval & Generation**: The `rag` module searches ChromaDB for the top 4 most relevant chunks, injects them into a prompt, and asks Gemini 2.5 Flash to generate an answer with citations.
5. **Response**: The answer and page numbers are returned to React and rendered as a chat bubble.

---

## 4. Key Engineering Fixes Implemented

- **Thread-Safe TTS**: Previously, `edge-tts` caused crashes due to internal `ThreadPoolExecutor` shutdown conflicts. This was solved by creating a dedicated TTS worker thread that spawns a fresh `asyncio` event loop for every speech utterance.
- **Differentiated Intervention Logic**: The chatbot now distinguishes between *Fatigue* and *Distraction*. Distraction (e.g., looking at a phone) triggers an immediate firm reminder to refocus. Fatigue triggers a gentle suggestion to take a break, but *only* if the user has been studying for at least 20 minutes continuously.
- **Single Source of Truth**: Removed legacy, conflicting dictionaries in `dispatcher.py`. All state is now centralized in `main.py` and synced via `state_bridge` to ensure the Voice AI, Vision AI, and React UI are always in perfect sync.
