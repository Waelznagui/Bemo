from robot_assistant.paths import PROJECT_ROOT
import os
import logging
from google import genai
import groq
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(PROJECT_ROOT / ".env")

# Set environment variables to suppress Hugging Face warnings
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"

# ==================== LOGGING CONFIGURATION ====================
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger("rag_system")

# ==================== API CLIENTS ====================
# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "your_gemini_api_key_here")
client = genai.Client(api_key=GEMINI_API_KEY)

# Configure Groq API
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "your_groq_api_key_here")
try:
    groq_client = groq.Groq(api_key=GROQ_API_KEY)
except Exception as e:
    logger.error(f"Groq API config error: {e}")
    groq_client = None

# ==================== PATHS AND MODELS ====================
from robot_assistant.paths import DATA_DIR, UPLOAD_DIR
PDF_PATH = str(UPLOAD_DIR / "document.pdf")
FAISS_INDEX_PATH = str(DATA_DIR / "docs.faiss")
CHUNKS_METADATA_PATH = str(DATA_DIR / "chunks_metadata.json")
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"

# ==================== CHUNKING PARAMETERS ====================
CHUNK_SIZE = 600
CHUNK_OVERLAP = 120
separators = [
    "\n\n",   # paragraphs first
    "\n",     # then lines
    ". ",     # then sentences
    " ",      # then words
]

# ==================== RETRIEVAL PARAMETERS ====================
RETRIEVAL_K = 6          # Number of chunks returned per query (was 4)
EMBEDDING_DIMENSION = 384


LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY", "your_langsmith_api_key_here")
LANGCHAIN_TRACING_V2 = True