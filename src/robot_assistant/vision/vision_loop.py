import queue
import threading

import cv2
import time

# Import the architecture components
from .camera_capture import CameraCapture
from .face_detector import FaceDetector
from .face_recognizer import FaceRecognizer
from .fatigue_detector import FatigueDetector
from .distraction_detector import DistractionDetector
from .vision_state_manager import VisionStateManager
from .event_emitter import EventEmitter

def draw_hud(frame, state: dict):
    """(Optional Developer Vision) Draws the telemetry to the raw frame."""
    if not state.get("face_present"):
        cv2.putText(frame, "Waiting for face...", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,255), 2)
        return
        
    x = state.get("face_x", 0)
    y = state.get("face_y", 0)
    w = state.get("face_w", 0)
    h = state.get("face_h", 0)
    name = state.get("identity_name", "")
    
    # Bounding box
    color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
    cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
    
    # Identity
    cv2.putText(frame, f"ID: {name}", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    if state.get("identity_is_thinking"):
        cv2.putText(frame, "Comparing...", (x, y+h+20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

    # Master State
    user_state = state.get("user_state_label", "unknown").upper()
    state_color = (0, 255, 0)
    if user_state == "FATIGUED": state_color = (0, 0, 255)
    if user_state == "DISTRACTED": state_color = (0, 165, 255)
    
    cv2.putText(frame, f"STATE: {user_state}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, state_color, 3)
    cv2.putText(frame, f"Fatigue: {state.get('fatigue_level')}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)



class VisionPipeline:
    def __init__(self):
        self.event_queue = queue.Queue()
        import os
        self.laptop_api_url = os.environ.get("LAPTOP_API_URL")
        
        threading.Thread(target=self.vision_worker, daemon=True).start()

    def vision_worker(self):
        camera=CameraCapture()
        detectors = [
            FaceDetector(),
            FaceRecognizer(),
            FatigueDetector(),
            DistractionDetector()
        ]
        state_manager = VisionStateManager()
        last_event_time = 0
        Event_COOLDOWN = 10.0

        try:
            for frame in camera.get_frames():
                context = {}
                for detector in detectors:
                    result = detector.process(frame, context)
                    if result:
                        context.update(result)
                final_state = state_manager.merge([context])
                user_state = final_state.get("user_state_label", "unknown").upper()

                if user_state in ["FATIGUED", "DISTRACTED"]:
                    current_time = time.time()
                    if current_time - last_event_time > Event_COOLDOWN:
                        confidence_val = final_state.get("fatigue_level")
                        # Handle string confidence values (e.g., "High", "Low", "None") by converting to float
                        if isinstance(confidence_val, str):
                            confidence = 0.8 if confidence_val == "High" else (0.4 if confidence_val == "Low" else 0.0)
                        else:
                            confidence = float(confidence_val) if confidence_val is not None else 0.6
                        
                        evt = {
                            "type": user_state,
                            "confidence": confidence,
                            'raw_state': final_state}
                        
                        if self.laptop_api_url:
                            import requests
                            try:
                                requests.post(f"{self.laptop_api_url}/api/device/vision", json=evt)
                                print(f"\n[VisionPipeline] Sent {user_state} event to LAPTOP_API_URL!")
                            except Exception as e:
                                print(f"\n[VisionPipeline] Failed to send {user_state} to laptop: {e}")
                        else:
                            self.event_queue.put(evt)
                            print(f"\n[VisionPipeline] Triggered {user_state} event!")
                        last_event_time = current_time
                draw_hud(frame, final_state)
                cv2.imshow("Vision Pipeline", frame)
                if cv2.waitKey(1) & 0xFF == 27:  # ESC
                    break
        finally:
            camera.close()
            cv2.destroyAllWindows()
    def detect(self):
        """
        Called by the Orchestrator's vision_loop.
        Blocks until the vision worker puts an actionable event into the queue.
        """
        event = self.event_queue.get()  # Blocking wait
        return event