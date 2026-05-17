"""
eval/tune_p3_topk1.py — Run P3 with top_k=1 on a 15-question stratified subset.
Demonstrates the speed/accuracy dial.
"""
import json
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

from pipelines.pipeline3_graphrag import run

QUESTIONS_PATH = PROJ_ROOT / "eval" / "questions.json"
OUTPUT_PATH = PROJ_ROOT / "eval" / "results_topk1_subset.json"

DIFFICULTIES = ["1-hop", "2-hop", "3-hop", "4-hop", "hybrid-graph-text"]
N_PER_DIFFICULTY = 3
RATE_LIMIT_SECONDS = 30


def select_subset(questions):
    subset, seen = [], {d: 0 for d in DIFFICULTIES}
    for q in questions:
        diff = q.get("difficulty", "?")
        if diff in seen and seen[diff] < N_PER_DIFFICULTY:
            subset.append(q)
            seen[diff] += 1
    return subset


def main():
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    subset = select_subset(questions)
    print(f"Selected {len(subset)} questions for top_k=1 eval ({N_PER_DIFFICULTY}/difficulty)")

    existing = []
    if OUTPUT_PATH.exists():
        existing = json.loads(OUTPUT_PATH.read_text(encoding="utf-8")).get("results", [])
        print(f"Resuming: {len(existing)} already done")
    done_ids = {r["id"] for r in existing}
    results = list(existing)

    for i, q in enumerate(subset):
        if q["id"] in done_ids:
            continue
        print(f"\n[{i+1}/{len(subset)}] {q['id']} [{q.get('difficulty')}]")
        try:
            r = run(q["question"], top_k=1)
            results.append({
                "id": q["id"],
                "difficulty": q.get("difficulty"),
                "question": q["question"],
                "ground_truth": q.get("ground_truth", ""),
                "answer": r.get("answer", ""),
                "total_tokens": r.get("total_tokens", 0),
                "latency_seconds": r.get("latency_seconds", 0),
            })
            OUTPUT_PATH.write_text(
                json.dumps({"results": results, "top_k": 1}, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            print(f"  → {r.get('latency_seconds', 0):.1f}s · {r.get('total_tokens', 0)} tokens")
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            continue
        time.sleep(RATE_LIMIT_SECONDS)

    if results:
        avg_tokens = sum(r["total_tokens"] for r in results) / len(results)
        avg_latency = sum(r["latency_seconds"] for r in results) / len(results)
        print(f"\n=== Summary (top_k=1) ===")
        print(f"  N: {len(results)}")
        print(f"  Avg tokens:  {avg_tokens:.0f}  (vs 2,144 at top_k=2)")
        print(f"  Avg latency: {avg_latency:.1f}s (vs 18.7s at top_k=2)")


if __name__ == "__main__":
    main()