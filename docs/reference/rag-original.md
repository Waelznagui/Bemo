import sys

content = """# 🤖 Advanced RAG System API for PDF Question Answering

A production-ready **Retrieval-Augmented Generation (RAG) API** built with FastAPI, designed to serve as the brain for a Smart Study Robot. It handles asynchronous PDF uploads, local vector storage with ChromaDB, and intelligent Q&A using Google's Gemini 2.5 Flash.

---

## 🏗️ The System Flow (Architecture)

The workflow is strictly divided into two non-blocking phases to ensure the API remains fast and responsive.

### Phase 1: Ingestion (Upload)
1. **Client** sends a PDF and a `user_id` to `POST /upload`.
2. **FastAPI** instantly saves the file to disk and returns a success response so the UI does not freeze.
3. **Background Task** silently takes over to:
   - Extract text from the PDF using PyMuPDF (tracking exact page numbers).
   - Split the text into overlapping chunks.
   - Embed the chunks using a local `SentenceTransformer` (`multilingual-e5-small`).
   - Upsert the embeddings and metadata persistently into local **ChromaDB** (`data/chroma/`).

### Phase 2: Retrieval & Generation (Chat)
1. **Client** asks a question by hitting `POST /ask`.
2. **Query Rewriting**: Gemini reformulates the user's raw question to optimize it for a search engine.
3. **Semantic Search**: ChromaDB compares the query against the stored document embeddings to find the most relevant chunks.
4. **Answer Generation**: Gemini 2.5 synthesizes a final answer, strictly citing the retrieved information and exact page numbers.

---

## ⚙️ Configuration & Setup

### 1. Prerequisites
- Python 3.8+
- Google Gemini API key ([Get one here](https://aistudio.google.com/app/apikey))
- Groq API key (optional, for intermediate chunk compression)

### 2. Environment Variables (`.env`)
Create a `.env` file in the root directory alongside `main.py` and configure your keys:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Installation
```bash
# Create and activate virtual environment
python -m venv venv

# Windows
venv\\Scripts\\activate

# Linux/Mac
source venv/bin/activate

# Install all dependencies
pip install -r requirements.txt

# Ensure backend-specific modules are installed
pip install fastapi uvicorn python-multipart chromadb
```

---

## 🚀 How to Run & Test the API

To start the server with hot-reloading enabled, use the following exact command:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
*(⚠️ **Note for Windows users**: Do not use `python main.py` directly, as it can cause background port freezing during development).*

### Testing the Endpoints via Swagger UI
FastAPI automatically generates an interactive documentation page. Open your browser and go to:
👉 **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**

From this UI, you can fully test the RAG flow:

#### 1. `GET /` (Health Check)
- **Purpose**: Verify the server is online.
- **Response**: `{"message": "Study Robot AI Backend is running"}`

#### 2. `POST /upload` (Upload a Document)
- **Parameters**: 
  - `user_id` (string): Enter an ID (e.g., `user_123`)
  - `file` (UploadFile): Select a PDF from your local machine.
- **Purpose**: Instantly returns a document ID and triggers the background indexing loop (Extraction -> Chunking -> ChromaDB).

#### 3. `POST /ask` (Query the Document)
- **Parameters**:
  - `query` (string): Your question (e.g., "Quels sont les objectifs de ce projet?").
- **Purpose**: Searches the Chroma vector database and returns the AI-generated answer complete with sources (page numbers and distance metrics).

---

## 📁 Project Structure

```
PFA/
├── main.py                   # FastAPI server and route registration
├── routes/
│   └── upload.py             # Background task logic & upload API endpoint
├── utils.py                  # Core logic (Extraction, Chunking, ChromaDB integration)
├── rag.py                    # RAG Pipeline (Gemini generation logic)
├── config.py                 # Environment variables and API clients
├── data/
│   ├── uploads/              # Raw PDFs saved here
│   └── chroma/               # Persistent ChromaDB vector database directory
├── requirements.txt          # Python dependencies
└── README.md                 # Project documentation
```

---

## 🔧 Internal Parameters (Advanced Configuration)
Inside `config.py`, you can tweak:
- `CHUNK_SIZE = 600`
- `CHUNK_OVERLAP = 120`
- `EMBEDDING_MODEL = "intfloat/multilingual-e5-small"`

Inside `rag.py` / `utils.py`:
- `RETRIEVAL_K = 4` (Number of chunks returned by ChromaDB)
"""

with open("README.md", "w", encoding="utf-8") as f:
    f.write(content)

print("README.md successfully updated.")
