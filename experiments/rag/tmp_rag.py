import pymupdf
import json
import os
import logging
from typing import List, Dict, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter as RCTS
from sentence_transformers import SentenceTransformer
import numpy as np
import faiss
from google import genai
from google.genai import types
from rank_bm25 import BM25Okapi 
import groq  # Import Groq for compression
import time
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"

# ==================== CONFIGURATION ====================
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)

# Configure Gemini API (set your API key here or use environment variable)
# GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_KEY=os.getenv("GEMINI_API_KEY", "your_gemini_api_key_here")
client = genai.Client(api_key=GEMINI_API_KEY)

# Configure Groq API
# Set this to your actual Groq API key
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "your_groq_api_key_here")
try:
    groq_client = groq.Groq(api_key=GROQ_API_KEY)
except Exception as e:
    logger.error(f"Groq API config error: {e}")
    groq_client = None

_model_cache=  None



PDF_PATH = r"C:\Users\DELL\Downloads\Cahier des Charges Robot Assistant Ã‰tude.pdf"
FAISS_INDEX_PATH = "docs.faiss"
CHUNKS_METADATA_PATH = "chunks_metadata.json"
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
CHUNK_SIZE = 600
CHUNK_OVERLAP = 120

def get_model():
    global _model_cache
    if _model_cache is None:
        _model_cache = SentenceTransformer(EMBEDDING_MODEL)
    return _model_cache

separators=[
            "\n\n",   # paragraphs first
            "\n",     # then lines
            ". ",     # then sentences
            " ",      # then words
        ]
RETRIEVAL_K = 4  # Number of chunks to retrieve
EMBEDDING_DIMENSION = 384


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




# ==================== PDF EXTRACTION ====================
def extract_text_from_pdf(pdf_path: str) -> Tuple[str, Dict]:
    """
    Extract text from PDF with page tracking
    Returns: (full_text, page_mapping)
    """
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
    
    splitter = RCTS(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,separators=separators)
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
    
    prompt += """\nPour chaque texte, extrais UNIQUEMENT les phrases pertinentes pour rÃ©pondre Ã  la question. 
Formate ta rÃ©ponse trÃ¨s exactement comme ceci, ligne par ligne:
Texte 1: [phrases pertinentes ou "NON_PERTINENT"]
Texte 2: [phrases pertinentes ou "NON_PERTINENT"]
..."""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",  # Fast and capable 8B model
            messages=[
                {"role": "system", "content": "Tu es un assistant strict qui extrait des informations."},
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
                    if extracted != "NON_PERTINENT" and extracted != '["NON_PERTINENT"]':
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
    model = SentenceTransformer(EMBEDDING_MODEL)
    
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
# ==================== QUERY REWRITING ====================
def rewrite_query(original_query: str) -> str:
    """Rewrite the query to improve retrieval"""
    prompt = f"""Reformule cette question de maniÃ¨re plus prÃ©cise pour amÃ©liorer la recherche dans un document.
Retourne UNIQUEMENT la question reformulÃ©e, sans explication.

Question originale: {original_query}"""

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.3)
        )
        if response and response.text:
            return response.text.strip()
    except Exception as e:
        logger.error(f"Error rewriting query (rate limit likely): {e}")
        
    return original_query

# ==================== RETRIEVAL WITH RE-RANKING ====================
def retrieve_relevant_chunks(
    query: str,
    index: faiss.IndexFlatL2,
    model: SentenceTransformer,
    chunks: List[str],
    chunk_manager: ChunkManager,
    k: int = RETRIEVAL_K
) -> List[Dict]:
    """
    Retrieve relevant chunks and return with metadata and similarity scores
    
    This improved version:
    1. Encodes the query to a vector
    2. Searches FAISS index for k nearest neighbors
    3. Calculates similarity scores
    4. Adds metadata to each chunk
    5. Returns ranked results
    """
    logger.info(f"Retrieving top {k} chunks for query: {query}")
    query= rewrite_query(query)  # Ensure query is rewritten before retrieval
    # Encode query
    query_vector = model.encode(query)
    
    # Search FAISS index
    distances, indices = index.search(np.array([query_vector]).astype('float32'), k=k)
    
    # Convert distances to similarity scores (lower distance = higher similarity)
    retrieved_results = []
    for distance, idx in zip(distances[0], indices[0]):
        if idx >= 0 and idx < len(chunks):
            # Convert L2 distance to similarity score (0-1, higher is better)
            similarity_score = 1 / (1 + distance)
            retrieved_results.append({
                "text": chunks[idx],
                "metadata": chunk_manager.metadata[idx],
                "similarity_score": float(similarity_score),
                "distance": float(distance)
            })
    
    logger.info(f"Retrieved {len(retrieved_results)} chunks with scores: {[r['similarity_score'] for r in retrieved_results]}")
    return retrieved_results


def retrieve_with_rewriting(query, index, model, chunks, chunk_manager):
    query = rewrite_query(query)
    all_results = {}
    
    for q in queries:
        results = hybrid_search(q, index, model, chunks, chunk_manager, k=3)
        for r in results:
            idx = r['metadata']['chunk_index']
            if idx not in all_results:
                all_results[idx] = r
            else:
                # Keep highest score
                if r['similarity_score'] > all_results[idx]['similarity_score']:
                    all_results[idx] = r
    
    return sorted(all_results.values(), key=lambda x: x['similarity_score'], reverse=True)[:4]
# ==================== HYBRID SEARCH â€” BM25 + SEMANTIC ====================
def hybrid_search(query: str, chunks: List[str], chunk_manager: ChunkManager, index: faiss.IndexFlatL2, model: SentenceTransformer, k: int = RETRIEVAL_K,alpha :float =0.5 ) -> List[Dict]:

    query= rewrite_query(query)  # Ensure query is rewritten before retrieval
    query_vec= model.encode(query)
    distances, indices = index.search(np.array([query_vec]).astype('float32'), k=k)  # Get more candidates for re-ranking
    semantic_scores={idx: 1/(1+dist) for dist, idx in zip(distances[0], indices[0]) }
    bm25 = BM25Okapi([chunk.split() for chunk in chunks])
    bm25_scores_raw = bm25.get_scores(query.lower().split())
    bm25_scores = {idx: score for idx, score in enumerate(bm25_scores_raw) }
    all_indices = set(semantic_scores) | set(bm25_scores)
    final_scores = {
        i: alpha * semantic_scores.get(i, 0) + (1-alpha) * bm25_scores.get(i, 0)
        for i in all_indices
    }
    
    # Get top k indices
    top_indices = sorted(final_scores, key=final_scores.get, reverse=True)[:k]
    
    # Format results as a list of dictionaries
    results = []
    for idx in top_indices:
        if 0 <= idx < len(chunks):
            results.append({
                "text": chunks[idx],
                "metadata": chunk_manager.metadata[idx],
                "similarity_score": final_scores[idx]
            })
            
    return results
# ==================== GEMINI RESPONSE GENERATION ====================
def generate_response_with_gemini(
    query: str,
    context_chunks: List[Dict],
    temperature: float = 0.7
) -> str:
    
    logger.info("Generating response with Gemini...")
    
    # Format context with metadata
    context_text = ""
    for i, chunk in enumerate(context_chunks, 1):
        page = chunk['metadata'].get('page', 'Unknown')
        context_text += f"\n[Source {i} - Page {page}]\n{chunk['text']}\n"
        context_text += f"(Similarity: {chunk.get('similarity_score', 'N/A'):.2%})\n"
    
    # Create system prompt
    system_prompt = """Tu es un assistant expert qui rÃ©pond UNIQUEMENT Ã  partir du contexte fourni.

RÃ¨gles strictes:
1. Si l'information n'est pas dans le contexte â†’ dis "Je ne trouve pas cette information dans le document"
2. Cite toujours la page source: (Page X)
3. RÃ©ponds en franÃ§ais, de maniÃ¨re structurÃ©e
4. Sois prÃ©cis et concis"""
    
    # Create user prompt
    user_prompt = f"""Contexte (extraits pertinents du document):
{context_text}

---

Question: {query}

RÃ©ponds Ã  partir UNIQUEMENT du contexte fourni ci-dessus."""
    
    try:
        # Call Gemini API
        response = client.models.generate_content(
            model='gemini-2.5-flash', # 'gemini-1.5-pro' is legacy, use 2.5-flash
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
                #max_output_tokens=1024,
            ),
        )
        
        answer = response.text
        logger.info("Response generated successfully")
        return answer
    
    except Exception as e:
        if "429" in str(e):
            logger.error("Rate limit hit during generation! Waiting 30s before retrying...")
            time.sleep(30)
            try:
                response = client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=temperature,
                        #max_output_tokens=1024,
                    ),
                )
                return response.text
            except Exception as retry_e:
                logger.error(f"Error generating response on retry: {retry_e}")
                return f"Erreur de quota Gemini (Rate Limit). Veuillez rÃ©essayer plus tard."
        logger.error(f"Error generating response: {e}")
        return f"Erreur lors de la gÃ©nÃ©ration de la rÃ©ponse: {str(e)}"

_index_cache = None
_chunks_cache = None
# ==================== MAIN RAG PIPELINE ====================
def run_rag_pipeline(query: str, force_rebuild: bool = False) -> Dict:
    """
    Complete RAG pipeline:
    1. Extract text from PDF
    2. Create chunks with metadata
    3. Build/load FAISS index
    4. Retrieve relevant chunks
    5. Generate answer with Gemini
    """
    global _index_cache, _chunks_cache

    logger.info("=" * 60)
    logger.info("Starting RAG Pipeline")
    logger.info("=" * 60)
    
    try:
        # Step 1: Extract text from PDF
        text, page_mapping = extract_text_from_pdf(PDF_PATH)
        
        # Step 2: Chunk text with metadata
        chunks, chunk_manager = chunk_text_with_metadata(text, page_mapping)
        chunk_manager.save_metadata(CHUNKS_METADATA_PATH)
    
        # Step 3: Create/load FAISS index
        model = get_model()
        if _index_cache is None or force_rebuild:
            _index_cache, _ = create_or_load_index(chunks, force_rebuild)
            _chunks_cache = (chunks, chunk_manager)
        
        
        # Step 4: Retrieve relevant chunks
        retrieved_chunks = hybrid_search(
            query=query,
            index=_index_cache,
            model=model,
            chunks=chunks,
            chunk_manager=chunk_manager,
            k=RETRIEVAL_K
        )
        

        # Step 5: Generate response with Gemini
        answer = generate_response_with_gemini(query, retrieved_chunks)
        
        result = {
            "query": query,
            "retrieved_chunks_count": len(retrieved_chunks),
            "answer": answer,
            "sources": [
                {
                    "page": chunk['metadata']['page'],
                    "similarity_score": chunk['similarity_score']
                }
                for chunk in retrieved_chunks
            ]
        }
        
        logger.info("RAG Pipeline completed successfully")
        return result
    
    except Exception as e:
        logger.error(f"Error in RAG pipeline: {e}")
        return {"error": str(e), "query": query}




# ==================== EXECUTION ====================
if __name__ == "__main__":
    # Example query in French
    queries = [
        "qu'elles sont les FonctionnalitÃ©s Principales du robot",
        "Quels sont les objectifs du projet?"
    ]
    
    for query in queries:
        print("\n" + "=" * 60)
        print(f"Query: {query}")
        print("=" * 60)
        query_rewritten = rewrite_query(query)
        result = run_rag_pipeline(query_rewritten)
        
        if "error" not in result:
            print(f"\nAnswer:\n{result['answer']}")
            print(f"\nSources Used: {result['sources']}")
        else:
            print(f"Error: {result['error']}")
            
        # Add sleep to avoid hitting 5 requests/minute API limit
        print("\nWaiting 20 seconds to respect API rate limits...")
        time.sleep(20)



