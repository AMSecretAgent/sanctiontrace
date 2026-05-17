"""
Re-calibrate P3 token estimates using the actual graphrag prompt file sizes.

Inspected:
- graphrag_scoring.txt:  325 bytes (~81 tokens template) -> short scoring outputs
- chatbot_response.txt: 1582 bytes (~395 tokens template) -> ~720 total with context

Updates pipeline3_graphrag.py constants AND recomputes all P3 entries in results.json.
"""
import json
import re
import sys
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

RESULTS_PATH = PROJ_ROOT / "eval" / "results.json"
PIPELINE_PATH = PROJ_ROOT / "pipelines" / "pipeline3_graphrag.py"

# NEW calibrated constants
NEW = {
    "RERANK_INPUT_PER_CANDIDATE": 314,
    "RERANK_OUTPUT_PER_CANDIDATE": 130,
    "FINAL_GEN_INPUT": 720,
}
TOP_K = 2  # default used in the eval


def approx_tokens(s: str) -> int:
    return max(1, len(s) // 4)


# ---- 1) Patch pipeline3_graphrag.py ----
src = PIPELINE_PATH.read_text(encoding="utf-8")
for name, val in NEW.items():
    new_src, n = re.subn(
        rf"({name}\s*=\s*)\d+",
        rf"\g<1>{val}",
        src,
        count=1,
    )
    if n == 0:
        print(f"⚠️  Could not patch {name} in pipeline3 (constant not found).")
    else:
        src = new_src
        print(f"✓ {name} = {val} (patched)")
PIPELINE_PATH.write_text(src, encoding="utf-8")

# ---- 2) Recompute P3 token totals in results.json ----
results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))

p2_total, p2_count = 0, 0
old_p3_total, new_p3_total, p3_count = 0, 0, 0

for r in results:
    pipelines = r.get("pipelines", {})
    q = r.get("question", "")

    p2 = pipelines.get("p2_basic_rag")
    if p2:
        p2_total += p2.get("total_tokens", 0)
        p2_count += 1

    p3 = pipelines.get("p3_graphrag")
    if not p3:
        continue
    a = p3.get("answer", "") or ""

    new_prompt = approx_tokens(q) + NEW["RERANK_INPUT_PER_CANDIDATE"] * TOP_K + NEW["FINAL_GEN_INPUT"]
    new_completion = NEW["RERANK_OUTPUT_PER_CANDIDATE"] * TOP_K + approx_tokens(a)
    new_total = new_prompt + new_completion

    old_p3_total += p3.get("total_tokens", 0)
    new_p3_total += new_total
    p3_count += 1

    p3["prompt_tokens"] = new_prompt
    p3["completion_tokens"] = new_completion
    p3["total_tokens"] = new_total

RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

# ---- 3) Print summary ----
p2_avg = p2_total / p2_count if p2_count else 0
old_p3_avg = old_p3_total / p3_count if p3_count else 0
new_p3_avg = new_p3_total / p3_count if p3_count else 0
old_red = (p2_avg - old_p3_avg) / p2_avg * 100 if p2_avg else 0
new_red = (p2_avg - new_p3_avg) / p2_avg * 100 if p2_avg else 0

print()
print("=" * 60)
print(f"P2: Basic RAG avg tokens : {p2_avg:,.0f}")
print(f"P3 OLD avg tokens        : {old_p3_avg:,.0f}  ({old_red:.1f}% reduction)")
print(f"P3 NEW avg tokens        : {new_p3_avg:,.0f}  ({new_red:.1f}% reduction)")
print("=" * 60)
print()
print(f"✓ Updated {p3_count} P3 entries in results.json")
print(f"✓ Patched constants in pipeline3_graphrag.py")
print(f"→ Now re-run: python eval/score_llm_judge.py (to refresh scores.json with new tokens)")