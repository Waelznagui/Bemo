"""Filesystem locations shared by runtime, API, voice and vision."""
import os
from pathlib import Path

PROJECT_ROOT = Path(os.environ.get("ROBOT_ASSISTANT_HOME", Path(__file__).resolve().parents[2])).resolve()
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"
UPLOAD_DIR = DATA_DIR / "uploads"
CHROMA_DIR = DATA_DIR / "chroma"
FACES_DIR = DATA_DIR / "faces"
DB_PATH = DATA_DIR / "study.db"
