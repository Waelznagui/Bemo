# Distributed Architecture Plan: Raspberry Pi + Laptop

The goal is to split the current monolithic architecture so that the **heavy computational tasks** (RAG, LLM orchestration, Dashboard, Database) run on your **Laptop**, while the **sensor-dependent tasks** (Camera, Vision Pipeline, Microphone, Voice Pipeline) run on the **Raspberry Pi**. 

## User Review Required

Please review the proposed architecture below. Splitting the system into two devices means they must communicate over your local Wi-Fi network. The Laptop will act as a central "Hub/Server" and the Raspberry Pi will act as an "Edge Client".

> [!WARNING] 
> **Performance Consideration:** Running MediaPipe (Face Landmarker), DeepFace, and Vosk locally on a Raspberry Pi can still be quite demanding depending on the Pi model (Pi 4 vs Pi 5). If the Pi struggles to process these pipelines, an alternative is to have the Pi simply *stream* the raw camera feed and audio to the laptop, and have the laptop do *all* the AI processing.

## Open Questions

> [!IMPORTANT]
> 1. Which Raspberry Pi model are you using? (e.g., Raspberry Pi 4 8GB, Pi 5?)
> 2. Do you want the Raspberry Pi to perform the Vision/Voice AI processing locally (sending only events like "User is Fatigued" to the laptop), OR do you want the Pi to just send the raw video/audio stream to the laptop for processing? (The plan below assumes the Pi does the processing).

---

## Proposed Distributed Architecture

```mermaid
graph TB
    subgraph "Raspberry Pi (Edge Client)"
        CAM[Camera] --> VIS[Vision Pipeline]
        MIC[Microphone] --> VOSK[Vosk STT & Intent]
        TTS_PI[TTS Engine & Speakers]
        
        VIS -- "HTTP POST (Fatigue/Distraction Events)" --> NET
        VOSK -- "HTTP POST (Voice Commands)" --> NET
        NET -- "WebSocket (TTS Commands)" --> TTS_PI
    end

    subgraph "Local Network (Wi-Fi)"
        NET((Local Network Router))
    end

    subgraph "Laptop (Hub / Server)"
        FASTAPI[FastAPI Server :8000]
        ORCH[Orchestrator main.py]
        RAG[RAG & Gemini]
        DB[(SQLite DB)]
        DASH[React Dashboard]
        
        NET --> FASTAPI
        FASTAPI --> ORCH
        ORCH --> RAG
        ORCH --> FASTAPI
        FASTAPI --> DASH
    end
```

### 1. How to Connect Them
To connect the Raspberry Pi to the Dashboard and RAG on the Laptop:
1. **Network:** Both devices must be connected to the same Wi-Fi network.
2. **Laptop Server:** You will run the FastAPI server and Dashboard on the Laptop, bound to your Laptop's local IP address (e.g., `192.168.1.100`) instead of `localhost`.
3. **HTTP REST API:** The Laptop will expose new API endpoints (e.g., `POST /api/device/vision_event` and `POST /api/device/voice_command`). When the Pi detects fatigue or hears a command, it sends a simple JSON message to the Laptop.
4. **WebSocket for TTS:** Since the Orchestrator on the laptop will decide *when* the robot should speak (e.g., "Take a break" or answering a RAG query), the Pi will maintain a WebSocket connection to the Laptop. The Laptop sends the text over this connection, and the Pi uses `edge-tts` to play it through its speakers.

---

## Proposed Changes

We will create two separate entry points: `laptop_main.py` and `pi_main.py`.

### Laptop Component (The Server)

#### [NEW] `laptop_main.py`
This will replace the current `main.py` on the laptop. It will launch the FastAPI server, Database, and RAG system, but will **not** launch the local camera or microphone threads. It will rely on network endpoints to receive sensor data.

#### [MODIFY] `api/server.py`
We will add endpoints to receive data from the Pi:
- `POST /api/device/vision`: Receives JSON like `{"fatigue_level": "High", "distracted": false}`. Updates the `state_bridge`.
- `POST /api/device/voice`: Receives JSON like `{"intent": "START_SESSION", "text": "start my session"}`. Forwards to the Orchestrator.
- `WS /ws/pi_device`: A dedicated WebSocket for the Laptop to send text-to-speech commands *back* to the Pi.

### Raspberry Pi Component (The Client)

#### [NEW] `pi_main.py`
A lightweight orchestrator that runs exclusively on the Pi. It starts three threads:
1. **Vision Thread**: Runs the camera capture and Mediapipe.
2. **Voice Thread**: Runs Vosk STT and local intent classification.
3. **WebSocket Client Thread**: Connects to the Laptop to listen for TTS commands and plays them via the Pi's speakers.

#### [MODIFY] `vision/event_emitter.py`
Instead of pushing to a local Python `Queue`, it will use the `requests` library to send an HTTP POST request to `http://<LAPTOP_IP>:8000/api/device/vision`.

#### [MODIFY] `voice/action/dispatcher.py`
Instead of routing commands directly to the local orchestrator, it will send the classified intent via HTTP POST to `http://<LAPTOP_IP>:8000/api/device/voice`.

## Verification Plan
1. Start `laptop_main.py` on the Laptop. Note the Laptop's local IP (e.g. `192.168.1.X`).
2. Start the React dashboard.
3. Configure the `pi_main.py` on the Raspberry Pi with the Laptop's IP address.
4. Start `pi_main.py` on the Raspberry Pi.
5. Manually trigger a voice command on the Pi and verify it registers on the Laptop's dashboard.
6. Verify that RAG responses from the Laptop are successfully sent back to the Pi and spoken aloud.
