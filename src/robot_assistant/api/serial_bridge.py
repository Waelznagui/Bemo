import serial
import threading
import time
from robot_assistant.api import state_bridge

# IMPORTANT: Change this to the exact COM port your ESP is connected to (e.g., "COM3", "COM4")
# You can check this in Device Manager -> Ports (COM & LPT)
import os
SERIAL_PORT = os.getenv("SERIAL_PORT", "COM8")  
BAUD_RATE = int(os.getenv("SERIAL_BAUD_RATE", "115200"))

def serial_monitor_loop():
    last_sent_state = None
    ser = None
    
    while True:
        # 1. Attempt to keep the serial connection alive
        if ser is None or not ser.is_open:
            try:
                ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
                print(f"[Serial Bridge] Connected to ESP on {SERIAL_PORT}")
            except serial.SerialException:
                # If ESP isn't plugged in, just wait and retry later silently
                time.sleep(2)
                continue
                
        try:
            # 2. Grab the live state from the orchestrator
            snap = state_bridge.get_snapshot()
            current_state = snap.get("current_state", "normal")
            fatigue_level = snap.get("fatigue_level", "None")
            
            # 3. Determine the string to send. Prioritize specific alerts.
            state_to_send = "normal"
            if current_state == "distracted":
                state_to_send = "distracted"
            elif fatigue_level in ["High", "Medium"]:
                state_to_send = "fatigued"
                
            # 4. Only send if the state has changed to prevent flooding the ESP
            if state_to_send != last_sent_state:
                cmd = f"{state_to_send}\n"
                ser.write(cmd.encode('utf-8'))
                ser.flush()
                last_sent_state = state_to_send
                print(f"[Serial Bridge] Sent to ESP: {state_to_send}")
                
        except (serial.SerialException, OSError):
            print("[Serial Bridge] Connection lost. Reconnecting...")
            if ser:
                ser.close()
            ser = None
            
        # Check for state updates every 1 second
        time.sleep(1)

def start_serial_bridge():
    thread = threading.Thread(target=serial_monitor_loop, daemon=True)
    thread.start()
