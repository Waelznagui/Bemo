import traceback
from deepface import DeepFace
import numpy as np
try:
    DeepFace.find(img_path=np.zeros((224, 224, 3), dtype=np.uint8), db_path='faces_db', model_name='ArcFace', detector_backend='retinaface', enforce_detection=False, silent=True)
except Exception as e:
    traceback.print_exc()
