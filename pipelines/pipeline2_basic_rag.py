"""
Pipeline 2: Basic RAG.
Question -> embed -> ChromaDB top-5 -> stuffed prompt -> Gemini -> answer + metrics.
"""

import os
import time
from dotenv import load_dotenv

import chromadb
from chromadb.utils import embedding_functions
import google.generativeai as genai

# --- Setup ---
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env")

genai.configure(api_key=API_KEY)

DB_DIR          = "data/processed/chromadb"
COLLECTION_NAME = "sanctiontrace"
EMBED_MODEL     = "all-MiniLM-L6-v2"
MODEL_NAME = "gemini-2.5-flash-lite"
TOP_K           = 5

INPUT_COST_PER_1M  = 0.075
OUTPUT_COST_PER_1M = 0.30

_collection = None


def get_collection():
    """Lazy-load the ChromaDB collection once per process."""
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=DB_DIR)
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBED_MODEL
        )
        _collection = client.get_collection(
            name=COLLECTION_NAME, embedding_function=ef
        )
    return _collection


def answer_query(question: str) -> dict:
    """Retrieve top-K chunks, stuff into prompt, call Gemini."""
    collection = get_collection()

    # Retrieve
    results = collection.query(query_texts=[question], n_results=TOP_K)
    chunks  = results["documents"][0]
    sources = [m["source"] for m in results["metadatas"][0]]

    context = "\n\n---\n\n".join(
        f"[Source: {src}]\n{chunk}"
        for chunk, src in zip(chunks, sources)
    )

    prompt = (
        "You are a financial crime compliance analyst. "
        "Use the following retrieved context to answer the question. "
        "If the context doesn't contain enough information to answer, say so explicitly.\n\n"
        f"=== Context ===\n{context}\n\n"
        f"=== Question ===\n{question}\n\n"
        "Answer:"
    )

    model = genai.GenerativeModel(MODEL_NAME)
    start = time.time()
    response = model.generate_content(prompt)
    latency = time.time() - start

    usage             = response.usage_metadata
    prompt_tokens     = usage.prompt_token_count
    completion_tokens = usage.candidates_token_count

    cost_usd = (
        (prompt_tokens     / 1_000_000) * INPUT_COST_PER_1M +
        (completion_tokens / 1_000_000) * OUTPUT_COST_PER_1M
    )

    return {
        "answer":            response.text,
        "prompt_tokens":     prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens":      prompt_tokens + completion_tokens,
        "latency_seconds":   round(latency, 3),
        "cost_usd":          round(cost_usd, 6),
        "model":             MODEL_NAME,
        "retrieved_sources": sources,
    }


if __name__ == "__main__":
    test_question = "What is FinCEN and what is its role in fighting money laundering?"
    print(f"Q: {test_question}\n")

    result = answer_query(test_question)

    print(f"A: {result['answer']}\n")
    print("--- Metrics ---")
    print(f"Prompt tokens:     {result['prompt_tokens']}")
    print(f"Completion tokens: {result['completion_tokens']}")
    print(f"Total tokens:      {result['total_tokens']}")
    print(f"Latency:           {result['latency_seconds']}s")
    print(f"Cost (USD equiv):  ${result['cost_usd']}")
    print(f"Retrieved from:")
    for src in result["retrieved_sources"]:
        print(f"  - {src}")
# Alias for the eval harness â€” keeps the interface uniform across all pipelines.
run = answer_query

