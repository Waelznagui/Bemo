from robot_assistant.rag.rag import run_rag_pipeline
from robot_assistant.rag.utils import get_latest_chromadb_collection

def main():
    # 1. Optionnel : vérifier si on a bien des documents dans la base
    collection = get_latest_chromadb_collection()
    if collection:
        print(f"✅ Base de données trouvée avec {collection.count()} chunks enregistrés.\n")
    else:
        print("❌ Aucune base de données trouvée. Il faut un PDF.\n")

    # 2. Poser une série de questions
    questions = [
        "Quelles sont les informations principales du document ?",
        # Ajoutez vos propres questions ici pour tester
    ]

    for q in questions:
        print(f"🤖 Question : {q}")
        print("-" * 50)
        
        # Lancer le RAG
        result = run_rag_pipeline(q)
        
        # Mettre en forme la réponse
        print(f"📖 Réponse générée :\n{result.get('answer', 'Aucune réponse')}\n")
        print(f"🔍 Chunks sourcés trouvés : {result.get('retrieved_chunks_count', 0)}")
        print("=" * 50, "\n")

if __name__ == "__main__":
    main()