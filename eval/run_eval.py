"""
eval/run_eval.py — Run all eval questions × all 3 pipelines.

Output: eval/results.json
Resumable: re-running skips already-completed question/pipeline combos.
Rate-limited: stays under Gemini's 15 RPM free tier.

Usage:
    cd C:\\Users\\Akansha Mishra\\sanctiontrace
    $env:TG_SECRET = "..."
    python eval\\run_eval.py
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))
sys.path.insert(0, str(PROJ_ROOT / "pipelines"))

import pipeline1_llm_only
import pipeline2_basic_rag
import pipeline3_graphrag

# (name, module, post-call sleep in seconds for rate limiting)
PIPELINES = [
    ("p1_llm_only",  pipeline1_llm_only,  5.0),
    ("p2_basic_rag", pipeline2_basic_rag, 5.0),
    ("p3_graphrag",  pipeline3_graphrag,  30.0),  # ~6 internal LLM calls per query
]

QUESTIONS_PATH = Path(__file__).parent / "questions.json"
RESULTS_PATH = Path(__file__).parent / "results.json"


def load_results():
    if RESULTS_PATH.exists():
        try:
            return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        except Exception:
            print("Existing results.json unparseable — starting fresh.")
            return []
    return []


def save_results(results):
    RESULTS_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def find_or_create_row(results, q):
    for r in results:
        if r["id"] == q["id"]:
            return r
    row = {
        "id": q["id"],
        "question": q["question"],
        "ground_truth": q.get("ground_truth", ""),
        "difficulty": q.get("difficulty", "unknown"),
        "pipelines": {},
        "errors": {},
    }
    results.append(row)
    return row


def print_summary(results):
    names = [p[0] for p in PIPELINES]
    stats = {p: {"n": 0, "tokens": 0, "cost": 0.0, "latency": 0.0} for p in names}
    for r in results:
        for pname, pres in r.get("pipelines", {}).items():
            if pname not in stats:
                continue
            stats[pname]["n"] += 1
            stats[pname]["tokens"] += pres.get("total_tokens", 0)
            stats[pname]["cost"] += pres.get("cost_usd", 0)
            stats[pname]["latency"] += pres.get("latency_seconds", 0)

    print("\n== Summary ==")
    print(f"{'Pipeline':<15} {'OK':<5} {'Tot Toks':<10} {'Avg Toks':<10} {'Avg Latency':<13} {'Total Cost':<12}")
    print("-" * 70)
    for pname in names:
        s = stats[pname]
        n = s["n"] or 1
        print(
            f"{pname:<15} {s['n']:<5} {s['tokens']:<10} "
            f"{s['tokens']//n:<10} {s['latency']/n:.2f}s{'':<8} ${s['cost']:.4f}"
        )


def main():
    if not QUESTIONS_PATH.exists():
        print(f"FATAL: {QUESTIONS_PATH} does not exist.")
        sys.exit(1)

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    results = load_results()

    total_calls = len(questions) * len(PIPELINES)
    done_calls = sum(len(r.get("pipelines", {})) for r in results)
    print(f"Eval: {len(questions)} questions × {len(PIPELINES)} pipelines = {total_calls} calls")
    print(f"Already done: {done_calls}. Remaining: {total_calls - done_calls}.\n")

    for i, q in enumerate(questions, 1):
        row = find_or_create_row(results, q)
        diff = q.get("difficulty", "?")
        print(f"\n[{i}/{len(questions)}] {q['id']} ({diff}): {q['question'][:70]}...")

        for pname, pmod, sleep_after in PIPELINES:
            if pname in row["pipelines"]:
                print(f"  [skip]  {pname}")
                continue

            print(f"  [run]   {pname} ...", end=" ", flush=True)
            t0 = time.perf_counter()
            try:
                result = pmod.run(q["question"])
                row["pipelines"][pname] = result
                elapsed = time.perf_counter() - t0
                ans_preview = (result.get("answer", "") or "")[:60].replace("\n", " ")
                print(f"OK ({result.get('total_tokens', 0)} tok, {elapsed:.1f}s) -> {ans_preview}...")
            except Exception as exc:
                row["errors"][pname] = f"{type(exc).__name__}: {str(exc)[:300]}"
                elapsed = time.perf_counter() - t0
                print(f"FAIL ({elapsed:.1f}s): {type(exc).__name__}: {str(exc)[:150]}")
                traceback.print_exc(limit=2)

            save_results(results)
            time.sleep(sleep_after)

    print_summary(results)
    print(f"\nResults saved to {RESULTS_PATH}")


if __name__ == "__main__":
    main()