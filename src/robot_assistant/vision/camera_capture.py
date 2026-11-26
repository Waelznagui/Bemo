import cv2
import numpy as np
import os

class CameraCapture:
    """SOURCE -> yields raw frames from the camera or a network stream."""
    def __init__(self, source=0):
        pi_stream = os.environ.get("PI_VIDEO_STREAM_URL")
        if pi_stream:
            print(f"[CameraCapture] Using network stream: {pi_stream}")
            source = pi_stream
        else:
            print(f"[CameraCapture] Using local webcam index: {source}")
            
        self.cap = cv2.VideoCapture(source)

    def get_frames(self):
        while self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            yield frame

    def close(self):
        if self.cap.isOpened():
            self.cap.release()