"""
Pipeline 1: LLM-only (no retrieval).
Baseline for benchmarking â€” worst-case token usage.
"""

import os
import time
from dotenv import load_dotenv
import google.generativeai as genai

# --- Setup ---
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env")

genai.configure(api_key=API_KEY)

MODEL_NAME = "gemini-2.5-flash-lite"   # free-tier flash model

# Pricing per 1M tokens (USD). Free tier = $0 actual,
# but we report equivalent paid cost for the benchmark story.
INPUT_COST_PER_1M  = 0.075
OUTPUT_COST_PER_1M = 0.30


def answer_query(question: str) -> dict:
    """Send a question to Gemini with no retrieval context."""
    model = genai.GenerativeModel(MODEL_NAME)

    prompt = (
        "You are a financial crime compliance analyst. "
        "Answer the following question using your own knowledge. "
        "If you don't have enough information to answer confidently, "
        "say so explicitly instead of guessing.\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )

    start = time.time()
    response = model.generate_content(prompt)
    latency = time.time() - start

    usage = response.usage_metadata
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
    print(f"Model:             {result['model']}")
# Alias for the eval harness — keeps the interface uniform across all pipelines.
run = answer_query

