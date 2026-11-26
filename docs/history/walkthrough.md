# Distributed Study Robot — Walkthrough

I have successfully refactored your Study Robot system to support a **distributed architecture** over your local network! The heavy AI computations and the dashboard will now run entirely on your Laptop, while the Raspberry Pi will act as a lightweight edge client to capture camera and microphone data.

Here is a summary of the changes made and how to run the new system.

## 1. What Was Changed
- **Laptop Server (`laptop_main.py`)**: A new orchestrator was created specifically for the Laptop. It runs the RAG system, the Dashboard WebSocket feeds, the Database, and the AI Proactive intervention engine (Groq). It does *not* launch the local camera or microphone.
- **FastAPI Endpoints (`api/server.py`)**: Added three new connection points for the Pi:
  - `POST /api/device/vision`: Receives fatigue/distraction events.
  - `POST /api/device/voice`: Receives intent classifications (e.g., `START_SESSION`).
  - `WS /ws/pi_device`: A dedicated WebSocket for the laptop to send Text-to-Speech strings (like "Time is up! Take a break.") back to the Pi.
- **Pi Client (`pi_main.py`)**: A new script designed specifically for the Raspberry Pi. It captures video and audio, runs the Mediapipe face pipeline and Vosk local STT, and forwards the lightweight extracted events to the Laptop. It also listens on the WebSocket for any speech it needs to play through its speakers.
- **Vision Pipeline (`vision/vision_loop.py`)**: Modified to automatically send HTTP POST requests instead of using local queues when the `LAPTOP_API_URL` environment variable is detected.

---

## 2. How to Run It

You now have two separate launch commands depending on the device you are on.

### On your Laptop (The Server)

1. Find your Laptop's local IP address on your Wi-Fi network (e.g., `192.168.1.100`).
2. Open a terminal and run the new laptop orchestrator:
```bash
cd PFA
python laptop_main.py
```
3. Open a second terminal and start the React dashboard (it will connect to `localhost:8000` locally):
```bash
cd PFA/dashbord
npm run dev
```

### On your Raspberry Pi (The Edge Client)

1. Open the `pi_main.py` file on the Pi and update line 11 to match your Laptop's IP address:
```python
LAPTOP_IP = os.environ.get("LAPTOP_IP", "192.168.1.100") # Update this!
```
2. Make sure the Pi is connected to the same Wi-Fi network as the laptop.
3. Because the Pi now uses WebSockets to receive speech, make sure the `websockets` library is installed on the Pi:
```bash
pip install websockets requests
```
4. Run the Pi Client:
```bash
python pi_main.py
```

> [!TIP]
> **Performance Check:** If your Raspberry Pi still struggles to run `pi_main.py` smoothly (due to Mediapipe Face Landmarker and Vosk STT), the next architectural step would be to transition to raw **Video/Audio streaming** (e.g., using WebRTC or RTSP) where the Pi does absolutely zero AI processing and purely sends raw pixels/audio to the laptop. However, the current setup perfectly isolates the RAG, Database, Dashboard, and Groq LLM processing away from the Pi!
