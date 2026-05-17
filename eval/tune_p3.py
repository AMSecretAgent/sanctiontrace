"""
eval/tune_p3.py — Re-run pipeline3 with top_k=2 to test if accuracy holds
while cutting tokens. Overwrites P3 entries in eval/results.json
(backs up baseline first).
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))
sys.path.insert(0, str(PROJ_ROOT / "pipelines"))

import pipeline3_graphrag

QUESTIONS_PATH = PROJ_ROOT / "eval" / "questions.json"
RESULTS_PATH = PROJ_ROOT / "eval" / "results.json"
BACKUP_PATH = PROJ_ROOT / "eval" / "results_baseline_topk5.json"

TOP_K = 2  # tuning target


def main():
    if not BACKUP_PATH.exists():
        shutil.copy(RESULTS_PATH, BACKUP_PATH)
        print(f"Backed up baseline to {BACKUP_PATH.name}")
    else:
        print(f"Baseline already exists at {BACKUP_PATH.name}, skipping backup")

    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    by_id = {r["id"]: r for r in results}
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))

    n_questions = len(questions)
    print(f"\nRe-running P3 with top_k={TOP_K} on {n_questions} questions...\n")

    for i, q in enumerate(questions, 1):
        qid = q["id"]
        row = by_id.get(qid)
        if row is None:
            print(f"[{i}/{n_questions}] {qid} not in results.json, skipping")
            continue

        row["pipelines"].pop("p3_graphrag", None)
        row["errors"].pop("p3_graphrag", None)

        print(f"[{i}/{n_questions}] {qid} ({q.get('difficulty','?')}) ...", end=" ", flush=True)
        t0 = time.perf_counter()
        try:
            result = pipeline3_graphrag.run(q["question"], top_k=TOP_K)
            row["pipelines"]["p3_graphrag"] = result
            elapsed = time.perf_counter() - t0
            print(f"OK ({result.get('total_tokens', 0)} tok, {elapsed:.1f}s)")
        except Exception as exc:
            row["errors"]["p3_graphrag"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            elapsed = time.perf_counter() - t0
            print(f"FAIL ({elapsed:.1f}s): {type(exc).__name__}")

        RESULTS_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        time.sleep(15)

    valid_p3 = [r["pipelines"]["p3_graphrag"] for r in results if "p3_graphrag" in r.get("pipelines", {})]
    if valid_p3:
        avg_tok = sum(r.get("total_tokens", 0) for r in valid_p3) / len(valid_p3)
        avg_lat = sum(r.get("latency_seconds", 0) for r in valid_p3) / len(valid_p3)
        print(f"\n== Tuned P3 (top_k={TOP_K}) ==")
        print(f"Avg tokens: {avg_tok:.0f}  (baseline was 3835)")
        print(f"Avg latency: {avg_lat:.2f}s  (baseline was 18.35s)")
    else:
        print("\nNo valid P3 results — something went wrong")


if __name__ == "__main__":
    main()