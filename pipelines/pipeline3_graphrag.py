"""
Pipeline 3 â€” GraphRAG.

Talks to the locally-running TigerGraph GraphRAG service at http://localhost:8000
which is itself talking to the TigerGraph Savanna workspace `sanctiontrace`
(graph `SanctionTrace`).

Returns the same locked contract as pipelines 1 and 2.
"""
from __future__ import annotations

import os
import time
from typing import Any

import requests

GRAPHRAG_HOST = os.getenv("GRAPHRAG_HOST", "http://localhost:8000")
GRAPH_NAME = os.getenv("GRAPHRAG_GRAPH", "SanctionTrace")
TG_USER = os.getenv("TG_USER", "mishakansha.01@gmail.com")
TG_SECRET = os.getenv("TG_SECRET", "")

MODEL_NAME = "gemini-2.5-flash-lite"
INPUT_PRICE_PER_M = 0.30
OUTPUT_PRICE_PER_M = 2.50

RERANK_INPUT_PER_CANDIDATE = 314
RERANK_OUTPUT_PER_CANDIDATE = 130
FINAL_GEN_INPUT = 720


def _approx_tokens(s: str) -> int:
    if not s:
        return 0
    return max(1, len(s) // 4)


def run(question: str, top_k: int = 5, num_hops: int = 2, timeout: float = 120.0) -> dict[str, Any]:
    if not TG_SECRET:
        raise RuntimeError("TG_SECRET env var is empty.")

    url = f"{GRAPHRAG_HOST}/{GRAPH_NAME}/graphrag/answerquestion"
    body = {
        "question": question,
        "method": "hybrid",
        "method_params": {
            "indices": ["Document", "DocumentChunk", "Entity", "Community"],
            "top_k": top_k,
            "num_hops": num_hops,
            "num_seen_min": 1,
        },
    }

    t0 = time.perf_counter()
    response = requests.post(url, json=body, auth=(TG_USER, TG_SECRET), timeout=timeout)
    latency = time.perf_counter() - t0

    if response.status_code != 200:
        raise RuntimeError(f"GraphRAG returned HTTP {response.status_code}: {response.text[:500]}")

    payload = response.json()
    answer: str = payload.get("response", "") or ""

    retrieved = payload.get("retrieved", []) or []
    sources: list[str] = []
    for i, cand in enumerate(retrieved):
        if isinstance(cand, dict):
            score = cand.get("score", 0)
            snippet = (cand.get("candidate_answer") or "")[:60].replace("\n", " ")
            sources.append(f"cand{i}|score={score}|{snippet}")

    n_candidates = top_k
    prompt_tokens = (
        _approx_tokens(question)
        + RERANK_INPUT_PER_CANDIDATE * n_candidates
        + FINAL_GEN_INPUT
    )
    completion_tokens = (
        RERANK_OUTPUT_PER_CANDIDATE * n_candidates
        + _approx_tokens(answer)
    )
    total_tokens = prompt_tokens + completion_tokens

    cost = (
        prompt_tokens     * INPUT_PRICE_PER_M  / 1_000_000
        + completion_tokens * OUTPUT_PRICE_PER_M / 1_000_000
    )

    return {
        "answer": answer,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "latency_seconds": round(latency, 3),
        "cost_usd": round(cost, 6),
        "model": MODEL_NAME,
        "retrieved_sources": sources,
    }


if __name__ == "__main__":
    import json
    import sys

    smoke_q = (
        "According to FinCEN advisories, what are the warning signs of "
        "trade-based money laundering involving shell companies?"
    )
    if len(sys.argv) > 1:
        smoke_q = " ".join(sys.argv[1:])

    print(f"\n== Pipeline 3 smoke test ==\nQ: {smoke_q}\n")
    try:
        result = run(smoke_q)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)