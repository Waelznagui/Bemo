# Architecture

The Python package is `robot_assistant`. Existing algorithms and API endpoints are
retained, with imports updated for the package layout.

* `runtime.robot`: local voice and vision pipelines, Groq conversational responses,
  queued speech, session management, API and ESP serial state bridge.
* `runtime.laptop`: Pi microphone stream, local laptop vision and speech, same API.
* `runtime.pi`: microphone WebSocket service consumed by the laptop.
* `api`: dashboard REST endpoints and live state WebSockets, SQLite persistence.
* `voice`: Vosk STT, command pre-routing, Hugging Face classifier, action dispatcher,
  legacy entity helper and edge-tts speech playback.
* `vision`: camera frames pass through face detection, identity, fatigue and
  distraction detectors, then the vision state manager emits events.
* `rag`: PDF extraction, chunking, embeddings, Chroma retrieval and Gemini responses.
* `planner`: deterministic subject scoring and schedule allocation.
* `paths`: shared project, model, upload, face, vector-store and SQLite paths.

The React dashboard communicates through `/api` and `/ws`. Backend modules share
the same `api.state_bridge` instance through package-qualified imports.

Legacy reports under `docs/reference` describe the prior project and may contain
old paths or design claims. Current entry points and paths are documented here
and in `setup.md`.
