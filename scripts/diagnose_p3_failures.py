"""
scripts/diagnose_p3_failures.py
Print every question that P3 GraphRAG failed, grouped by difficulty,
with the judge's reasoning and the first 400 chars of P3's answer.

The output is what we use to decide WHICH GraphRAG knob to tune.
Don't tune blind; tune to a diagnosis.

Run:
    python scripts/diagnose_p3_failures.py
"""
import json
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
results = json.loads((PROJ_ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
scores = json.loads((PROJ_ROOT / "eval" / "scores.json").read_text(encoding="utf-8"))
bert = {}
bp = PROJ_ROOT / "eval" / "bertscores.json"
if bp.exists():
    bert = json.loads(bp.read_text(encoding="utf-8"))

print("=" * 78)
print("P3 GraphRAG — failure diagnosis")
print("=" * 78)

by_diff = {}
for r in results:
    qid = r["id"]
    diff = r.get("difficulty", "?")
    verdict = scores.get("by_question", {}).get(qid, {}).get("p3_graphrag", {})
    if verdict.get("passed") is False:
        p3 = r.get("pipelines", {}).get("p3_graphrag", {})
        bq = bert.get("by_question", {}).get(qid, {}).get("p3_graphrag", {})
        by_diff.setdefault(diff, []).append({
            "qid": qid,
            "question": r["question"],
            "ground_truth": (r.get("ground_truth") or "")[:300],
            "p3_answer": (p3.get("answer") or "")[:400],
            "p2_passed": scores.get("by_question", {}).get(qid, {}).get("p2_basic_rag", {}).get("passed"),
            "p1_passed": scores.get("by_question", {}).get(qid, {}).get("p1_llm_only", {}).get("passed"),
            "reason": (verdict.get("reason") or "")[:350],
            "tokens": p3.get("total_tokens", 0),
            "latency": p3.get("latency_seconds", 0),
            "f1": bq.get("f1", 0),
        })

for diff in ["1-hop", "2-hop", "3-hop", "4-hop", "hybrid-graph-text"]:
    qs = by_diff.get(diff, [])
    if not qs:
        continue
    print(f"\n{'-' * 78}\n  {diff.upper()}  —  {len(qs)} P3 failures\n{'-' * 78}")
    for q in qs:
        # Did P1/P2 also fail? P1 fail + P3 fail = hard question. P1 pass + P3 fail = GraphRAG-specific issue.
        p1_tag = "P1 PASS" if q["p1_passed"] else "P1 fail"
        p2_tag = "P2 PASS" if q["p2_passed"] else "P2 fail"
        print(f"\n  [{q['qid']}]  ({p1_tag}, {p2_tag})")
        print(f"  Q: {q['question'][:130]}")
        print(f"  Tokens={q['tokens']} · {q['latency']:.1f}s · BERT F1={q['f1']:.3f}")
        print(f"  Judge reason: {q['reason']}")
        print(f"  P3 answer (first 400 chars):")
        for line in q["p3_answer"].split("\n")[:4]:
            print(f"    | {line[:120]}")
        print(f"  Ground truth (first 300 chars):")
        for line in q["ground_truth"].split("\n")[:3]:
            print(f"    | {line[:120]}")

total_failed = sum(len(v) for v in by_diff.values())
print(f"\n{'=' * 78}")
print(f"  TOTAL P3 FAILURES: {total_failed} / 40")
print(f"  By difficulty: " + ", ".join(f"{k}={len(v)}" for k, v in sorted(by_diff.items())))

# Categorize what kind of failure it looks like
p1_pass_p3_fail = sum(1 for qs in by_diff.values() for q in qs if q["p1_passed"])
p2_pass_p3_fail = sum(1 for qs in by_diff.values() for q in qs if q["p2_passed"])
all_three_fail = sum(1 for qs in by_diff.values() for q in qs if not q["p1_passed"] and not q["p2_passed"])
print(f"\n  Failure-mode breakdown:")
print(f"    P1 PASS + P3 fail  = {p1_pass_p3_fail}  (LLM parametric knew it; retrieval polluted context)")
print(f"    P2 PASS + P3 fail  = {p2_pass_p3_fail}  (vector RAG nailed it; graph retrieval missed)")
print(f"    All three failed   = {all_three_fail}  (genuinely hard; ground truth may be in a corpus gap)")
print("=" * 78)