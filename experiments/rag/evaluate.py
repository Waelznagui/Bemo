"""
RAG Evaluation Script — Méthodologie RAGAS-Inspired
=====================================================
Ce script évalue rigoureusement le système RAG avec 5 métriques professionnelles.

Métriques mesurées:
1. Context Precision      — Les chunks récupérés sont-ils tous pertinents ?
2. Context Recall         — Tous les chunks nécessaires ont-ils été retrouvés ?
3. Faithfulness           — La réponse est-elle fidèle au contexte (pas d'hallucination) ?
4. Answer Correctness     — La réponse correspond-elle à la réponse de référence ?
5. Retrieval Hit Rate     — Le bon passage est-il présent dans les K chunks récupérés ?

Approche:
- Génère automatiquement un jeu de test (Q/R) depuis ton vrai PDF
- Utilise Groq Llama-3.1 comme juge impartial (réponses 0.0 à 1.0)
- Produit un tableau de résultats complet et exportable

Usage:
    python rag/evaluate.py
"""

import os
import sys
import json
import time

# Fix imports — ajoute la racine du projet au PATH Python
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from robot_assistant.rag.rag import run_rag_pipeline
from robot_assistant.rag.utils import extract_text_from_pdf, get_latest_uploaded_pdf
from robot_assistant.rag.config import groq_client, logger

try:
    from tabulate import tabulate
except ImportError:
    print("❌ Module 'tabulate' manquant. Lancez: pip install tabulate")
    sys.exit(1)


# ============================================================
# ÉTAPE 1 : GÉNÉRATION AUTOMATIQUE DU JEU DE TEST
# ============================================================
def generate_eval_dataset(pdf_path: str, n_questions: int = 8) -> list[dict]:
    """
    Lit le PDF réel et demande à Groq de générer des paires Q/R précises
    basées sur le contenu RÉEL du document. Chaque paire contient:
    - question: la question à poser au RAG
    - reference_answer: la réponse correcte extraite du document
    - reference_context: le passage exact d'où vient la réponse
    """
    print(f"📄 Lecture du PDF : {os.path.basename(pdf_path)}")
    text, _ = extract_text_from_pdf(pdf_path)

    # On prend les 6000 premiers caractères pour ne pas dépasser le contexte
    excerpt = text[:6000].strip()

    prompt = f"""You are building a RAG evaluation dataset. Based on the following document excerpt, 
generate exactly {n_questions} question-answer pairs for testing a retrieval system.

RULES:
- Each question must be answerable DIRECTLY from the text excerpt below
- The reference_answer must be a short, factual quote or paraphrase from the text (1-3 sentences max)
- The reference_context must be a verbatim excerpt (30-80 words) from the text that contains the answer
- Questions should be diverse: definitions, comparisons, explanations, numbers/facts
- Write questions and answers in the SAME LANGUAGE as the document

Document excerpt:
---
{excerpt}
---

Respond ONLY with a valid JSON array, no markdown, no explanation:
[
  {{
    "question": "...",
    "reference_answer": "...",
    "reference_context": "..."
  }},
  ...
]"""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You output only valid JSON arrays. No markdown, no explanation."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=3000,
        )
        raw = response.choices[0].message.content.strip()
        # Nettoie les balises markdown si présentes
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        dataset = json.loads(raw.strip())
        print(f"✅ {len(dataset)} paires Q/R générées depuis le PDF\n")
        return dataset
    except Exception as e:
        print(f"❌ Erreur génération dataset: {e}")
        return []


# ============================================================
# ÉTAPE 2 : MÉTRIQUES D'ÉVALUATION
# ============================================================
def score_context_precision(question: str, chunks: list[str], reference_context: str) -> float:
    """
    Context Precision — Proportion de chunks récupérés qui sont vraiment pertinents.
    Formule: chunks_pertinents / total_chunks_récupérés
    Juge LLM détermine si chaque chunk est pertinent pour la question.
    """
    if not chunks:
        return 0.0

    relevant_count = 0
    for chunk in chunks:
        prompt = f"""Is the following text chunk relevant and useful for answering the given question?
Question: {question}
Text chunk: {chunk[:500]}

Answer with ONLY a valid JSON: {{"relevant": true}} or {{"relevant": false}}"""

        try:
            resp = groq_client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": "Output only JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
                max_tokens=20
            )
            result = json.loads(resp.choices[0].message.content)
            if result.get("relevant", False):
                relevant_count += 1
        except Exception:
            relevant_count += 0.5  # En cas d'erreur, on compte à moitié

    return round(relevant_count / len(chunks), 2)


def score_context_recall(question: str, chunks: list[str], reference_context: str) -> float:
    """
    Context Recall — Le passage de référence est-il bien couvert par les chunks récupérés ?
    Formule: LLM juge si reference_context est paraphrasé/contenu dans les chunks.
    Score: 0.0 (pas du tout) à 1.0 (complètement couvert)
    """
    if not chunks:
        return 0.0

    all_context = "\n\n".join([f"Chunk {i+1}: {c[:400]}" for i, c in enumerate(chunks)])

    prompt = f"""You are evaluating if the retrieved context covers the reference passage.

Reference passage (what should ideally be retrieved):
{reference_context}

Retrieved chunks:
{all_context}

Question: Does the retrieved context contain or paraphrase the key information from the reference passage?
Rate from 0.0 (not covered at all) to 1.0 (fully covered).

Output ONLY valid JSON: {{"recall_score": 0.8}}"""

    try:
        resp = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "Output only JSON with a single 'recall_score' field between 0.0 and 1.0."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
            max_tokens=30
        )
        result = json.loads(resp.choices[0].message.content)
        return round(float(result.get("recall_score", 0.0)), 2)
    except Exception:
        return 0.0


def score_faithfulness(question: str, chunks: list[str], generated_answer: str) -> float:
    """
    Faithfulness (Anti-Hallucination) — Chaque affirmation de la réponse 
    est-elle supportée par le contexte récupéré ?
    Score: 0.0 (hallucinations majeures) à 1.0 (fidèle à 100%)
    """
    if not generated_answer or not chunks:
        return 0.0

    context_str = "\n\n".join([f"Chunk {i+1}: {c[:400]}" for i, c in enumerate(chunks)])

    prompt = f"""Evaluate if the generated answer is fully supported by the context (no hallucinations).

Context retrieved from document:
{context_str}

Generated answer:
{generated_answer[:800]}

For each claim in the answer, check if it is supported by the context.
Score 1.0 if every claim is grounded in the context.
Score 0.0 if the answer contains major information not found in the context.

Output ONLY valid JSON: {{"faithfulness_score": 0.9, "reasoning": "brief reason"}}"""

    try:
        resp = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "Output only JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
            max_tokens=100
        )
        result = json.loads(resp.choices[0].message.content)
        return round(float(result.get("faithfulness_score", 0.0)), 2)
    except Exception:
        return 0.0


def score_answer_correctness(question: str, generated_answer: str, reference_answer: str) -> float:
    """
    Answer Correctness — La réponse générée correspond-elle à la réponse de référence ?
    Compare la réponse du RAG avec la vraie réponse extraite du PDF.
    Score: 0.0 (complètement fausse) à 1.0 (identique/équivalente)
    """
    if not generated_answer or not reference_answer:
        return 0.0

    prompt = f"""Compare the generated answer to the reference answer for the given question.

Question: {question}
Reference answer (ground truth): {reference_answer}
Generated answer: {generated_answer[:600]}

Evaluate semantic equivalence — do they convey the same key facts?
Ignore formatting differences. Focus on factual accuracy.

Output ONLY valid JSON: {{"correctness_score": 0.85}}"""

    try:
        resp = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "Output only JSON with a single 'correctness_score' between 0.0 and 1.0."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
            max_tokens=30
        )
        result = json.loads(resp.choices[0].message.content)
        return round(float(result.get("correctness_score", 0.0)), 2)
    except Exception:
        return 0.0


def score_retrieval_hit_rate(chunks: list[str], reference_context: str) -> float:
    """
    Retrieval Hit Rate — Le passage exact de référence est-il présent (ou très proche)
    dans les K chunks récupérés ? Métrique binaire calculée par similarité de texte.
    Score: 1.0 si trouvé, 0.0 sinon.
    """
    if not chunks or not reference_context:
        return 0.0

    # Overlap de mots entre référence et chaque chunk
    ref_words = set(reference_context.lower().split())
    for chunk in chunks:
        chunk_words = set(chunk.lower().split())
        overlap = len(ref_words & chunk_words) / len(ref_words) if ref_words else 0
        if overlap > 0.5:  # +50% des mots de référence trouvés → HIT
            return 1.0
    return 0.0


# ============================================================
# ÉTAPE 3 : PIPELINE D'ÉVALUATION PRINCIPAL
# ============================================================
def run_evaluation():
    print("=" * 65)
    print("  RAG EVALUATION — Métriques RAGAS-Inspired (LLM-as-a-Judge)")
    print("=" * 65)

    # Trouver le PDF
    try:
        pdf_path = get_latest_uploaded_pdf(
            upload_dir=os.path.join(os.path.dirname(__file__), "data", "uploads")
        )
    except FileNotFoundError:
        print("❌ Aucun PDF trouvé dans data/uploads/. Upload d'abord un document.")
        return

    # Générer le dataset depuis le vrai PDF
    dataset = generate_eval_dataset(pdf_path, n_questions=8)
    if not dataset:
        print("❌ Impossible de générer le dataset d'évaluation.")
        return

    results = []
    metric_totals = {
        "precision": 0, "recall": 0, "faithfulness": 0,
        "correctness": 0, "hit_rate": 0
    }

    for i, sample in enumerate(dataset, 1):
        question = sample["question"]
        reference_answer = sample["reference_answer"]
        reference_context = sample["reference_context"]

        print(f"\n[{i}/{len(dataset)}] {question}")

        # --- RAG Pipeline ---
        print("  → Récupération et génération en cours...")
        rag_output = run_rag_pipeline(question)
        generated_answer = rag_output.get("answer", "")
        chunks = [src.get("text", "") for src in rag_output.get("sources", [])]
        avg_sim = round(
            sum(src.get("similarity_score", 0) for src in rag_output.get("sources", [])) / len(chunks)
            if chunks else 0, 3
        )

        if not chunks:
            print("  ❌ Aucun chunk récupéré.")
            results.append([f"Q{i}", 0, 0, 0, 0, 0, avg_sim])
            continue

        print(f"  → {len(chunks)} chunks récupérés (score moyen: {avg_sim})")
        print("  → Évaluation des métriques en cours...")

        # --- Calcul des métriques ---
        precision   = score_context_precision(question, chunks, reference_context)
        time.sleep(1)  # Éviter le rate limit
        recall      = score_context_recall(question, chunks, reference_context)
        time.sleep(1)
        faithfulness = score_faithfulness(question, chunks, generated_answer)
        time.sleep(1)
        correctness = score_answer_correctness(question, generated_answer, reference_answer)
        time.sleep(1)
        hit_rate    = score_retrieval_hit_rate(chunks, reference_context)

        print(f"  ✅ Precision={precision} | Recall={recall} | Faithfulness={faithfulness} | Correctness={correctness} | Hit={hit_rate}")

        metric_totals["precision"]    += precision
        metric_totals["recall"]       += recall
        metric_totals["faithfulness"] += faithfulness
        metric_totals["correctness"]  += correctness
        metric_totals["hit_rate"]     += hit_rate

        results.append([
            f"Q{i}",
            f"{precision:.2f}",
            f"{recall:.2f}",
            f"{faithfulness:.2f}",
            f"{correctness:.2f}",
            f"{hit_rate:.0f}",
            f"{avg_sim:.3f}"
        ])

        time.sleep(2)  # Pause entre les questions

    # --- Calcul des moyennes ---
    n = len(dataset)
    avg_row = [
        "MOYENNE",
        f"{metric_totals['precision']/n:.2f}",
        f"{metric_totals['recall']/n:.2f}",
        f"{metric_totals['faithfulness']/n:.2f}",
        f"{metric_totals['correctness']/n:.2f}",
        f"{metric_totals['hit_rate']/n:.0%}",
        "—"
    ]

    # --- Affichage du tableau final ---
    print("\n\n" + "=" * 65)
    print("  RÉSULTATS FINAUX")
    print("=" * 65)
    headers = ["Question", "Ctx Prec.", "Ctx Recall", "Faithfulness", "Correctness", "Hit Rate", "Sim Score"]
    print(tabulate(results + [["—"*8]*7, avg_row], headers=headers, tablefmt="pretty"))

    print("""
📊 Définitions des métriques:
  Context Precision  — Proportion de chunks récupérés qui sont pertinents (0→1)
  Context Recall     — Le bon passage est-il bien couvert dans les chunks ? (0→1)
  Faithfulness       — La réponse est-elle fidèle au contexte ? (0=hallucin., 1=fidèle)
  Answer Correctness — La réponse correspond-elle à la vérité terrain ? (0→1)
  Hit Rate           — Le passage exact est-il récupéré parmi les K chunks ? (0% or 100%)
  Sim Score          — Score de similarité cosinus moyen des chunks (0→1)
""")

    # --- Export JSON pour rapport ---
    export = {
        "pdf": os.path.basename(pdf_path),
        "n_questions": n,
        "averages": {
            "context_precision":  round(metric_totals["precision"] / n, 3),
            "context_recall":     round(metric_totals["recall"] / n, 3),
            "faithfulness":       round(metric_totals["faithfulness"] / n, 3),
            "answer_correctness": round(metric_totals["correctness"] / n, 3),
            "hit_rate":           round(metric_totals["hit_rate"] / n, 3),
        }
    }
    out_path = os.path.join(os.path.dirname(__file__), "eval_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(export, f, indent=2, ensure_ascii=False)
    print(f"💾 Résultats exportés dans: {out_path}")


if __name__ == "__main__":
    run_evaluation()