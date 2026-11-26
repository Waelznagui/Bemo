import time
import os
import numpy as np
from typing import Dict, List, Tuple
from google.genai import types
from pathlib import Path
from robot_assistant.rag.config import (
    PDF_PATH,
    CHUNKS_METADATA_PATH,
    RETRIEVAL_K,
    client,
    groq_client,
    logger
)
from robot_assistant.rag.utils import (
    add_data_to_chromadb,
    extract_text_from_pdf,
    chunk_text_with_metadata,
    get_latest_chromadb_collection,
    hybrid_search,
    rewrite_query,
    get_model,
    ChunkManager
)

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
    system_prompt = """You are an expert AI research assistant, similar to NotebookLM. Your task is to answer the user's question based strictly on the provided context.

Strict Rules:
1. Answer ONLY using the provided text. If the information is missing, explicitly state that the document does not contain the answer. No outside knowledge should be used.
2. Always intelligently cite your sources using the provided page metadata, e.g., "[Page X]" or "(Source: Page X)".
3. Detect the language of the user's question (e.g., English, French, Arabic, etc.) and respond in that exact same language.
4. Structure your response clearly using markdown formatting (bullet points, bold text) for readability.
5. Provide comprehensive, synthesized answers across different document parts when applicable."""
    
    # Create user prompt
    user_prompt = f"""Context (Relevant document excerpts):
{context_text}

---

Question: {query}

Answer the question strictly using the context above."""
    
    try:
        # Call Gemini API
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
            ),
        )
        
        answer = response.text
        logger.info("Response generated successfully")
        return answer
    
    except Exception as e:
        if "429" in str(e):
            logger.error("Rate limit hit during generation! Attempting to use Groq as fallback...")
            if groq_client:
                try:
                    logger.info("Generating response with Groq fallback...")
                    response = groq_client.chat.completions.create(
                        model="llama-3.1-8b-instant",
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        temperature=temperature,
                        max_tokens=1024
                    )
                    answer = response.choices[0].message.content.strip()
                    logger.info("Response generated successfully with Groq fallback")
                    return answer
                except Exception as groq_e:
                    logger.error(f"Error generating response with Groq fallback: {groq_e}")
                    return f"Erreur de quota Gemini et échec du modèle de secours. Veuillez réessayer plus tard."
            else:
                logger.error("Groq client not available. Waiting 30s before retrying Gemini...")
                time.sleep(30)
                try:
                    response = client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=user_prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            temperature=temperature,
                        ),
                    )
                    return response.text
                except Exception as retry_e:
                    logger.error(f"Error generating response on retry: {retry_e}")
                    return f"Erreur de quota Gemini (Rate Limit). Veuillez réessayer plus tard."
        logger.error(f"Error generating response: {e}")
        return f"Erreur lors de la génération de la réponse: {str(e)}"

# ==================== MAIN RAG PIPELINE ====================
def run_rag_pipeline(query: str, force_rebuild: bool = False) -> Dict:
    """
    Complete RAG pipeline:
    1. Load the latest ChromaDB collection (built during upload)
    2. Retrieve relevant chunks via hybrid search
    3. Generate answer with Gemini
    """
    logger.info("=" * 60)
    logger.info("Starting RAG Pipeline")
    logger.info("=" * 60)
    
    try:
        # Step 1: Load embedding model and ChromaDB collection
        model = get_model()
        collection = get_latest_chromadb_collection()

        if collection is None or collection.count() == 0:
            return {
                "query": query,
                "retrieved_chunks_count": 0,
                "answer": "⚠️ No documents have been indexed yet. Please upload a PDF first and wait for indexing to complete.",
                "sources": []
            }

        # Step 2: Retrieve relevant chunks via hybrid search
        retrieved_chunks = hybrid_search(
            query=query,
            collection=collection,
            model=model,
            k=RETRIEVAL_K
        )

        if not retrieved_chunks:
            return {
                "query": query,
                "retrieved_chunks_count": 0,
                "answer": "I couldn't find relevant information in the uploaded documents for that question.",
                "sources": []
            }

        # Step 3: Generate response with Gemini
        answer = generate_response_with_gemini(query, retrieved_chunks)
        
        result = {
            "query": query,
            "retrieved_chunks_count": len(retrieved_chunks),
            "answer": answer,
            "sources": [
                {
                    "page": chunk['metadata'].get('page', 0),
                    "similarity_score": chunk.get('similarity_score', 0),
                    "text": chunk['text']
                }
                for chunk in retrieved_chunks
            ]
        }
        
        logger.info("RAG Pipeline completed successfully")
        return result
    
    except Exception as e:
        logger.error(f"Error in RAG pipeline: {e}")
        return {"error": str(e), "query": query}


class RAGSystem:
    def __init__(self):
        pass
    def answer_question(self, question: str) -> str:
        result = run_rag_pipeline(question)
        return result.get("answer", "Sorry, I couldn't generate an answer at this time.")