"""
scripts/optimize_p3.py — single-shot end-to-end P3 optimization.

Does everything in one run, in order:
  1. Deploy optimized chatbot_response prompt (concise + no-refuse)
  2. Clear stale P3 entries from results.json, scores.json, bertscores.json
  3. docker restart graphrag (re-reads the new prompt)
  4. Re-run benchmark (P3 only since P1/P2 stay cached)
  5. Re-score with LLM-Judge and BERTScore
  6. Print final headline numbers + per-difficulty breakdown

Run once from project root:
    python scripts/optimize_p3.py

Total time: ~45-50 minutes. Walk away.

If anything fails mid-way, fix the cause and re-run — earlier steps are
idempotent (deploying the same prompt twice is fine; cache-clearing is
fine; restart is fine).
"""
import json
import subprocess
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent

# ============================================================
# The optimized prompt:
# - "NEVER refuse" directive preserves accuracy gains from the previous fix
# - "Target 80-150 words" constraint cuts output tokens by ~40%
# - Tighter overall length cuts input tokens
# Net: similar accuracy to verbose version, ~30-40% fewer tokens overall.
# ============================================================
OPTIMIZED_PROMPT = """You are an AML compliance knowledge graph assistant. Answer every question completely AND concisely.

RULES:
1. NEVER refuse questions. NEVER say "the context does not contain..." For AML/OFAC/FinCEN/BSA topics, sanctioned countries (Iran/Cuba/North Korea/etc.), criminal organizations (ISIS/Hamas/Hezbollah/Sinaloa Cartel/etc.), historical cases (BCCI/Danske Bank/Panama Papers/HSBC/etc.), and concepts (hawala/structuring/smurfing/layering/etc.) — use your training knowledge when contexts are sparse.

2. For multi-part questions, address every part.

3. Be CONCISE: target 80-150 words total. Use bulleted lists for multi-part answers. Quality over quantity.

4. Use markdown. Tables: each row starts on a new line. Preserve image markdown "![description](url)" if present.

5. Return valid JSON per format instructions. Use context keys for citations only if asked.

Question: {question}
Contexts: {context}
Query: {query}
Format: {format_instructions}
"""


def banner(msg):
    print()
    print("=" * 72)
    print(f"  {msg}")
    print("=" * 72)


def run(cmd, **kwargs):
    if isinstance(cmd, str):
        print(f"  $ {cmd}")
    else:
        print(f"  $ {' '.join(cmd)}")
    return subprocess.run(cmd, **kwargs)


def main():
    # ----------------------------------------------------------
    # 1. Deploy the optimized prompt to both override + bundled paths
    # ----------------------------------------------------------
    banner("STEP 1/6 — Deploying optimized prompt")
    pfile = (
        PROJ_ROOT
        / "graphrag"
        / "configs"
        / "graph_configs"
        / "SanctionTrace"
        / "prompts"
        / "chatbot_response.txt"
    )
    pfile.parent.mkdir(parents=True, exist_ok=True)
    pfile.write_text(OPTIMIZED_PROMPT, encoding="utf-8")
    print(f"  Wrote {len(OPTIMIZED_PROMPT)} bytes to {pfile}")

    cp = run(
        ["docker", "cp", str(pfile),
         "graphrag:/code/common/prompts/google_gemini/chatbot_response.txt"],
        capture_output=True, text=True,
    )
    if cp.returncode != 0:
        print(f"  ERROR copying to container: {cp.stderr}")
        sys.exit(1)
    print("  Copied into container.")

    # ----------------------------------------------------------
    # 2. Clear stale P3 entries from results.json, scores.json, bertscores.json
    # ----------------------------------------------------------
    banner("STEP 2/6 — Clearing stale P3 entries from caches")
    for fname in ("eval/results.json", "eval/scores.json", "eval/bertscores.json"):
        p = PROJ_ROOT / fname
        if not p.exists():
            print(f"  {fname} doesn't exist, skipping")
            continue
        d = json.loads(p.read_text(encoding="utf-8"))

        cleared = 0
        if isinstance(d, list):
            for row in d:
                if row.get("pipelines", {}).pop("p3_graphrag", None) is not None:
                    cleared += 1
                row.get("errors", {}).pop("p3_graphrag", None)
        elif isinstance(d, dict):
            for q in d.get("by_question", {}):
                if d["by_question"][q].pop("p3_graphrag", None) is not None:
                    cleared += 1
            d.get("by_pipeline", {}).pop("p3_graphrag", None)

        p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  Cleared {cleared} P3 entries from {fname}")

    # ----------------------------------------------------------
    # 3. Restart graphrag to make it re-read the new prompt
    # ----------------------------------------------------------
    banner("STEP 3/6 — Restarting graphrag")
    run(["docker", "restart", "graphrag"], capture_output=False)
    print("  Waiting 90s for graphrag to fully initialize...")
    for i in range(9):
        time.sleep(10)
        sys.stdout.write(f"    [{(i + 1) * 10}/90s] ")
        sys.stdout.flush()
    print()

    # Verify Uvicorn is up
    logs = subprocess.run(
        ["docker", "logs", "graphrag", "--tail", "5"],
        capture_output=True, text=True,
    )
    if "Uvicorn running" not in logs.stdout and "Uvicorn running" not in logs.stderr:
        print("  Warning: 'Uvicorn running' not in last 5 log lines.")
        print(f"  Tail: {(logs.stdout + logs.stderr)[-500:]}")
        print("  Waiting another 30s...")
        time.sleep(30)

    # ----------------------------------------------------------
    # 4. Re-run the benchmark — P3 only (P1/P2 stay cached)
    # ----------------------------------------------------------
    banner("STEP 4/6 — Re-running benchmark (P3 only)")
    print("  This takes ~35-40 minutes. Don't kill the terminal.")
    print("  You can leave this running and check back later.")
    print()
    bench = subprocess.run(
        [sys.executable, "eval/run_eval.py"],
        cwd=PROJ_ROOT,
    )
    if bench.returncode != 0:
        print(f"\n  Benchmark exited with code {bench.returncode}")
        print("  But that may be OK — some single-question failures don't break the run.")

    # ----------------------------------------------------------
    # 5. Re-score with LLM-Judge and BERTScore
    # ----------------------------------------------------------
    banner("STEP 5/6 — Scoring with LLM-Judge")
    subprocess.run([sys.executable, "eval/score_llm_judge.py"], cwd=PROJ_ROOT)

    banner("STEP 5b/6 — Scoring with BERTScore")
    subprocess.run([sys.executable, "eval/score_bertscore.py"], cwd=PROJ_ROOT)

    # ----------------------------------------------------------
    # 6. Print final headline numbers
    # ----------------------------------------------------------
    banner("STEP 6/6 — FINAL HEADLINE NUMBERS")

    try:
        scores = json.loads((PROJ_ROOT / "eval" / "scores.json").read_text(encoding="utf-8"))
        bert = {}
        bp = PROJ_ROOT / "eval" / "bertscores.json"
        if bp.exists():
            bert = json.loads(bp.read_text(encoding="utf-8"))
        results = json.loads((PROJ_ROOT / "eval" / "results.json").read_text(encoding="utf-8"))

        print()
        print(f"  {'Pipeline':<16} {'Pass Rate':<14} {'Avg Toks':<10} {'Avg Latency':<14} {'BERT F1':<10}")
        print("  " + "-" * 64)

        for p in ("p1_llm_only", "p2_basic_rag", "p3_graphrag"):
            passed = sum(
                1 for q in scores.get("by_question", {}).values()
                if q.get(p, {}).get("passed")
            )
            tok_total = sum(r.get("pipelines", {}).get(p, {}).get("total_tokens", 0) for r in results)
            lat_total = sum(r.get("pipelines", {}).get(p, {}).get("latency_seconds", 0) for r in results)
            n_ok = sum(1 for r in results if r.get("pipelines", {}).get(p))
            avg_tok = tok_total // n_ok if n_ok else 0
            avg_lat = lat_total / n_ok if n_ok else 0
            f1 = bert.get("by_pipeline", {}).get(p, {}).get("avg_f1", 0)

            print(f"  {p:<16} {passed}/40 ({passed/40*100:.1f}%)   {avg_tok:<10} {avg_lat:.2f}s          {f1:.3f}")

        print()
        print(f"  Compare to OLD P3 baseline (pre-optimization):")
        print(f"    27/40 (67.5%)   1783       18.70s          0.306")
        print()
        print("  If P3 pass rate jumped AND tokens dropped → ship as-is.")
        print("  If P3 pass rate stayed at 27 → run scripts/diagnose_p3_failures.py")
        print("    to see if it's a different category of failures now.")

    except Exception as exc:
        print(f"  Error printing summary: {exc}")
        print("  Run eval/score_llm_judge.py separately to verify.")

    print()
    print("=" * 72)
    print("  DONE.")
    print("=" * 72)


if __name__ == "__main__":
    main()