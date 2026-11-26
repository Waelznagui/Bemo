import json
import os
import fitz as pymupdf
import faiss
import numpy as np
from typing import List, Dict, Tuple
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter as RCTS
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi
from google.genai import types
import chromadb
from chromadb import Client, PersistentClient

# Absolute path to the chroma store — always resolves to rag/data/chroma
from robot_assistant.paths import CHROMA_DIR, UPLOAD_DIR
CHROMA_PATH = str(CHROMA_DIR)
UPLOAD_DIR_PATH = str(UPLOAD_DIR)


from .config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    separators,
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    FAISS_INDEX_PATH,
    RETRIEVAL_K,
    client,
    groq_client,
    logger
)

_model_cache = None

def get_model() -> SentenceTransformer:
    """Load or retrieve the SentenceTransformer model from cache."""
    global _model_cache
    if _model_cache is None:
        _model_cache = SentenceTransformer(EMBEDDING_MODEL)
    return _model_cache

# ==================== CHUNK MANAGEMENT ====================
class ChunkManager:
    """Manages chunks with metadata (page numbers, section info)"""
    
    def __init__(self):
        self.chunks = []
        self.metadata = []
    
    def add_chunk(self, text: str, page_number: int = 0, section: str = ""):
        """Add a chunk with its metadata"""
        self.chunks.append(text)
        self.metadata.append({
            "page": page_number,
            "section": section,
            "chunk_index": len(self.chunks) - 1
        })
    
    def get_chunks_with_metadata(self, indices: List[int]) -> List[Dict]:
        """Get chunks with their metadata"""
        return [
            {
                "text": self.chunks[i],
                "metadata": self.metadata[i],
                "score": None  # Will be filled later
            }
            for i in indices if i < len(self.chunks)
        ]
    
    def save_metadata(self, path: str):
        """Save metadata for future reference"""
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, indent=2, ensure_ascii=False)
    
    def load_metadata(self, path: str):
        """Load saved metadata"""
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)

import glob

# ==================== PDF EXTRACTION ====================
def get_latest_uploaded_pdf(upload_dir: str = None) -> str:
    """Finds the most recently uploaded PDF in the configured upload directory."""
    if upload_dir is None:
        upload_dir = UPLOAD_DIR_PATH
    list_of_files = glob.glob(f"{upload_dir}/*.pdf")
    if not list_of_files:
        raise FileNotFoundError(f"No PDF files found in {upload_dir}")
    # Get the file with the most recent creation/modification time
    latest_file = max(list_of_files, key=os.path.getmtime)
    return latest_file

def extract_text_from_pdf(pdf_path: str = None) -> Tuple[str, Dict]:
    """
    Extract text from PDF with page tracking.
    If pdf_path is not provided, it grabs the latest PDF from data/uploads.
    Returns: (full_text, page_mapping)
    """
    if pdf_path is None:
        pdf_path = get_latest_uploaded_pdf()

    logger.info(f"Extracting text from PDF: {pdf_path}")
    
    doc = pymupdf.open(pdf_path)
    full_text = ""
    page_mapping = {}  # Maps character position to page number
    
    for page_num, page in enumerate(doc, 1):
        page_text = page.get_text()
        page_start = len(full_text)
        full_text += f"\n[PAGE {page_num}]\n" + page_text
        page_mapping[page_start] = page_num
    
    logger.info(f"Extracted {len(full_text)} characters from {len(doc)} pages")
    return full_text, page_mapping

# ==================== CHUNKING WITH METADATA ====================
def chunk_text_with_metadata(text: str, page_mapping: Dict) -> Tuple[List[str], ChunkManager]:
    """
    Split text into chunks and attach page metadata
    """
    logger.info("Chunking text with metadata...")
    
    splitter = RCTS(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, separators=separators)
    chunks = splitter.split_text(text)
    
    chunk_manager = ChunkManager()
    char_position = 0
    
    for chunk in chunks:
        # First, try to extract page from [PAGE] marker
        page_num = None
        if "[PAGE" in chunk:
            try:
                page_num = int(chunk.split("[PAGE")[1].split("]")[0])
            except:
                pass
        
        # If no marker found, use page_mapping to find the correct page
        if page_num is None:
            # Find which page this chunk belongs to by checking page_mapping
            for pos in sorted(page_mapping.keys(), reverse=True):
                if char_position >= pos:
                    page_num = page_mapping[pos]
                    break
            if page_num is None:
                page_num = 1
        
        chunk_manager.add_chunk(chunk, page_number=page_num)
        char_position += len(chunk)
    
    logger.info(f"Created {len(chunks)} chunks")
    return chunks, chunk_manager

def compress_chunks(query: str, chunks: List[Dict]) -> List[Dict]:
    if not groq_client:
        logger.error("Groq client not initialized. Falling back to uncompressed chunks.")
        return chunks

    # Combine chunks into a single prompt to save API calls
    prompt = f"Question: {query}\n\n"
    for i, chunk in enumerate(chunks):
        prompt += f"Texte {i+1}: {chunk['text']}\n"
    
    prompt += """\nFor each text, extract ONLY the sentences strictly relevant to answering the question. 
Format your response exactly like this, line by line, keeping the "Texte X:" prefix:
Texte 1: [relevant sentences or "NOT_RELEVANT"]
Texte 2: [relevant sentences or "NOT_RELEVANT"]
..."""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",  # Fast and capable 8B model
            messages=[
                {"role": "system", "content": "You are a strict data extraction assistant."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=800
        )
        result = response.choices[0].message.content.strip()
        
        # Parse the result
        lines = result.split('\n')
        compressed_chunks = []
        
        for i, chunk in enumerate(chunks):
            # Find the corresponding line for the text
            relevant_text = chunk['text'] # default to original
            prefix = f"Texte {i+1}:"
            for line in lines:
                if line.startswith(prefix):
                    extracted = line[len(prefix):].strip()
                    if extracted != "NOT_RELEVANT" and extracted != "NON_PERTINENT" and extracted != '["NOT_RELEVANT"]':
                        relevant_text = extracted
                    break
            
            # Create a copy so we don't mutate original
            new_chunk = chunk.copy()
            new_chunk['text'] = relevant_text
            compressed_chunks.append(new_chunk)

        return compressed_chunks
    except Exception as e:
        logger.error(f"Error compressing chunks with Groq: {e}")
        return chunks

# ==================== EMBEDDING & INDEXING ====================
def create_or_load_index(chunks: List[str], force_rebuild: bool = False) -> Tuple[faiss.IndexFlatL2, SentenceTransformer]:
    """
    Create FAISS index or load existing one
    force_rebuild: If True, recreate index even if it exists
    """
    logger.info(f"{'Rebuilding' if force_rebuild else 'Loading/Creating'} FAISS index...")
    
    # Load embedding model
    model = get_model()
    
    # Check if index exists
    if os.path.exists(FAISS_INDEX_PATH) and not force_rebuild:
        logger.info("Loading existing FAISS index")
        index = faiss.read_index(FAISS_INDEX_PATH)
    else:
        logger.info("Creating new FAISS index")
        # Encode all chunks into vectors
        vectors = model.encode(chunks, show_progress_bar=True)
        
        # Create FAISS index (L2 distance - Euclidean)
        index = faiss.IndexFlatL2(EMBEDDING_DIMENSION)
        index.add(np.array(vectors).astype('float32'))
        
        # Save index for future use
        faiss.write_index(index, FAISS_INDEX_PATH)
        logger.info(f"Saved FAISS index with {index.ntotal} vectors")
    
    return index, model


#chromadb implementation
def add_data_to_chromadb(collection_name: str, chunkmanager: ChunkManager, model: SentenceTransformer):
    """
    Create ChromaDB collection with COSINE distance metric and upsert chunks.
    """
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    secure_name = "pfa_rag_docs"

    try:
        collection = chroma_client.get_or_create_collection(
            name=secure_name,
            metadata={"hnsw:space": "cosine"}
        )
    except Exception:
        # Fallback if recreating is needed
        chroma_client.delete_collection(name=secure_name)
        collection = chroma_client.create_collection(name=secure_name, metadata={"hnsw:space": "cosine"})

    import uuid
    file_id = uuid.uuid4().hex[:6]
    # ChromaDB REQUIRES unique IDs for every single chunk across all uploads!
    ids = [f"doc_{file_id}_chunk_{i}" for i in range(len(chunkmanager.chunks))]

    # Pre-compute embeddings using the local SentenceTransformer model (with 'passage:' prefix)
    texts_to_embed = [f"passage: {text}" for text in chunkmanager.chunks]
    embeddings = model.encode(texts_to_embed, show_progress_bar=False).tolist()

    collection.upsert(
        documents=chunkmanager.chunks,
        metadatas=chunkmanager.metadata,
        embeddings=embeddings,
        ids=ids
    )
    logger.info(f"Indexed {len(chunkmanager.chunks)} chunks into ChromaDB (cosine metric).")
    return collection

def get_chromadb_collection(collection_name: str):
    """Fetch the existing collection for querying."""
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    return chroma_client.get_or_create_collection(
        name="pfa_rag_docs",
        metadata={"hnsw:space": "cosine"}
    )
    
def query_chromadb(collection, query_text: str, model, top_k: int = 4):
    """
    Query ChromaDB and convert cosine DISTANCE to cosine SIMILARITY.
    """
    n_results = min(top_k, collection.count())
    if n_results == 0:
        return []

    # Use 'query:' prefix for the question
    query_embedding = model.encode([f"query: {query_text}"]).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=n_results
    )

    retrieved_chunks = []
    for i in range(len(results["documents"][0])):
        cosine_distance = results["distances"][0][i]
        # Convert distance → similarity correctly for cosine space
        cosine_similarity = max(0.0, 1.0 - cosine_distance)
        retrieved_chunks.append({
            "text":      results["documents"][0][i],
            "metadata":  results["metadatas"][0][i],
            "distance":  cosine_distance,
            "similarity": cosine_similarity
        })

    return retrieved_chunks


# ==================== QUERY REWRITING ====================
def rewrite_query(original_query: str) -> str:
    """Rewrite the query to improve retrieval"""
    prompt = f"""You are a search query formulation expert. Rewrite the following question to be highly effective for vector and keyword-based document retrieval.
Keep the rewritten query in the exact same language as the original question.
Return ONLY the rewritten query, without any prefixes, quotes, or explanations.

Original question: {original_query}"""

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3)
        )
        if response and response.text:
            return response.text.strip()
    except Exception as e:
        if "429" in str(e) and groq_client:
            logger.warning("Gemini rate limit hit for query rewrite. Falling back to Groq...")
            try:
                response = groq_client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[
                        {"role": "system", "content": "You are a search query formulation expert."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=128
                )
                return response.choices[0].message.content.strip()
            except Exception as groq_e:
                logger.error(f"Error rewriting query with Groq fallback: {groq_e}")
        else:
            logger.error(f"Error rewriting query (rate limit likely): {e}")
        
    return original_query

# ==================== HYBRID SEARCH — BM25 + SEMANTIC ====================
def hybrid_search(
    query: str,
    collection,
    model: SentenceTransformer,
    k: int = RETRIEVAL_K,
    alpha: float = 0.6   # slightly favour semantic (cosine) over BM25
) -> List[Dict]:
    """
    Two-stage hybrid retrieval:
      1. Semantic (cosine similarity via ChromaDB) — captures conceptual meaning
      2. Keyword   (BM25Okapi, normalized to [0,1]) — captures exact terms/acronyms
    Fusion: score = alpha * semantic + (1-alpha) * bm25_normalized
    """
    # Rewrite the query for better retrieval coverage
    rewritten = rewrite_query(query)
    logger.info(f"Query rewritten: '{query}' → '{rewritten}'")

    all_data  = collection.get()
    chunks    = all_data['documents']
    metadatas = all_data['metadatas']

    if not chunks:
        logger.warning("No chunks found in the collection. Returning empty results.")
        return []

    # ── Stage 1: Semantic (cosine similarity, already in [0,1]) ──────────────
    # Over-fetch k*4 candidates to give BM25 re-ranking enough material
    candidate_pool = min(k * 4, len(chunks))
    chroma_results = query_chromadb(collection, rewritten, model, top_k=candidate_pool)

    semantic_scores: dict[int, float] = {}
    for res in chroma_results:
        try:
            idx = chunks.index(res['text'])
            # 'similarity' is already in [0,1] (1 - cosine_distance)
            semantic_scores[idx] = res['similarity']
        except ValueError:
            pass  # chunk text not found (shouldn't happen, skip safely)

    # ── Stage 2: BM25 keyword search, normalized to [0, 1] ──────────────────
    tokenized = [chunk.lower().split() for chunk in chunks]
    bm25 = BM25Okapi(tokenized)
    raw_bm25 = bm25.get_scores(rewritten.lower().split())

    # Normalize: divide by max so scores are in [0,1]
    max_bm25 = float(max(raw_bm25)) if max(raw_bm25) > 0 else 1.0
    bm25_scores: dict[int, float] = {
        idx: float(score) / max_bm25
        for idx, score in enumerate(raw_bm25)
    }

    # ── Stage 3: Weighted fusion ─────────────────────────────────────────────
    final_scores: dict[int, float] = {}
    for i in range(len(chunks)):
        sem  = semantic_scores.get(i, 0.0)
        bm25_s = bm25_scores.get(i, 0.0)
        final_scores[i] = alpha * sem + (1.0 - alpha) * bm25_s

    # Select top-k by fused score
    top_indices = sorted(final_scores, key=final_scores.get, reverse=True)[:k]

    results = []
    for idx in top_indices:
        if 0 <= idx < len(chunks):
            results.append({
                "text":             chunks[idx],
                "metadata":         metadatas[idx],
                "similarity_score": round(final_scores[idx], 4),
                "semantic_score":   round(semantic_scores.get(idx, 0.0), 4),
                "bm25_score":       round(bm25_scores.get(idx, 0.0), 4),
            })

    return results
















def get_latest_chromadb_collection():
    """
    Fetch the universal unified ChromaDB collection.
    """
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    return chroma_client.get_or_create_collection(
        name="pfa_rag_docs",
        metadata={"hnsw:space": "cosine"}
    )