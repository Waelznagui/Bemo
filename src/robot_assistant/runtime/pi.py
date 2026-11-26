from robot_assistant.paths import PROJECT_ROOT
import os
import asyncio
import sounddevice as sd
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import uvicorn
from dotenv import load_dotenv

# Load local environment (e.g. for LAPTOP_API_URL if set in .env)
load_dotenv(PROJECT_ROOT / ".env")

app = FastAPI(title="Pi Microphone Streamer")

# ── AUDIO STREAMING ──
SAMPLE_RATE = 16000
audio_queue = asyncio.Queue()

def audio_callback(indata, frames, time_info, status):
    """Callback for sounddevice to enqueue raw audio data."""
    if status:
        print(f"[Audio] Status: {status}")
    try:
        loop = asyncio.get_event_loop()
        loop.call_soon_threadsafe(audio_queue.put_nowait, bytes(indata))
    except Exception:
        pass

@app.websocket("/ws/audio")
async def audio_stream_endpoint(websocket: WebSocket):
    """Streams raw microphone bytes to the connected client."""
    await websocket.accept()
    print("[PI] Laptop connected to Audio Stream")
    
    # Clear old data
    while not audio_queue.empty():
        audio_queue.get_nowait()
        
    try:
        with sd.RawInputStream(
            samplerate=SAMPLE_RATE,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=audio_callback
        ):
            while True:
                data = await audio_queue.get()
                await websocket.send_bytes(data)
    except WebSocketDisconnect:
        print("[PI] Laptop disconnected from Audio Stream")
    except Exception as e:
        print(f"[PI] Audio stream error: {e}")

def main():
    print("==============================================")
    print(" Raspberry Pi Microphone Streamer")
    print(" Provides /ws/audio stream to the Laptop")
    print("==============================================")
    
    # 1. Run the FastAPI server to serve microphone stream
    uvicorn.run(app, host="0.0.0.0", port=5000, log_level="warning")


if __name__ == "__main__":
    main()
