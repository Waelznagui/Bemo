import os
import uuid
import logging
from fastapi import APIRouter, File, UploadFile, Form, BackgroundTasks
import fitz
from pathlib import Path

from robot_assistant.rag.config import PDF_PATH
from robot_assistant.rag.utils import add_data_to_chromadb, extract_text_from_pdf, chunk_text_with_metadata, get_model, UPLOAD_DIR_PATH

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/upload", tags=["Upload"])

# Use the absolute path from utils so it always points to rag/data/uploads
UPLOAD_DIR = UPLOAD_DIR_PATH
os.makedirs(UPLOAD_DIR, exist_ok=True)


def process_and_index_pdf(file_path: str, doc_id: str, doc_name: str, user_id: str):
    """
    Background task to extract text, chunk, embed, and store in the vector database.
    """
    logger.info(f"Background task started for doc_id={doc_id}, user_id={user_id}")

    # Step 1: Extract text from the specific uploaded file
    text, page_mapping = extract_text_from_pdf(file_path)

    # Step 2: Chunk text with metadata
    chunks, chunk_manager = chunk_text_with_metadata(text, page_mapping)

    # Step 3: Add chunks to ChromaDB (collection name = original filename)
    model = get_model()
    collection = add_data_to_chromadb(doc_name, chunk_manager, model)

    logger.info(f"Finished indexing document {doc_id} for user_id={user_id}")


@router.post("")
async def upload_pdf(
    background_tasks: BackgroundTasks,
    user_id: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Upload a PDF document. The document will be indexed in the background.
    """
    # 1. Generate unique document ID
    doc_id = str(uuid.uuid4())
    doc_name = file.filename or "unknown.pdf"

    # 2. Save the uploaded file locally
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id}_{doc_name}")
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    # 3. Calculate page count using PyMuPDF
    page_count = 0
    try:
        doc = fitz.open(file_path)
        page_count = len(doc)
        doc.close()
    except Exception as e:
        logger.error(f"Error reading PDF {doc_name} to count pages: {e}")

    # 4. Add the indexing job to background tasks
    background_tasks.add_task(process_and_index_pdf, file_path, doc_id, doc_name, user_id)

    # 5. Return immediate response
    return {
        "doc_id": doc_id,
        "doc_name": doc_name,
        "page_count": page_count,
        "status": "indexing"
    }