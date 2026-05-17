"""
eval/score_bertscore.py — BERTScore F1 (rescaled) for each pipeline.

Bonus criterion: average F1 (rescaled) ≥ 0.55.

Requires: pip install bert-score
"""
from __future__ import annotations

import json
from pathlib import Path

from bert_score import score as bertscore

PROJ_ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = PROJ_ROOT / "eval" / "results.json"
SCORES_PATH = PROJ_ROOT / "eval" / "bertscores.json"


def main():
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    pipeline_names = ["p1_llm_only", "p2_basic_rag", "p3_graphrag"]

    by_pipe = {p: {"qids": [], "refs": [], "cands": [], "diffs": []} for p in pipeline_names}
    for r in results:
        for pname in pipeline_names:
            if pname not in r.get("pipelines", {}):
                continue
            cand = r["pipelines"][pname].get("answer", "") or " "
            ref = r["ground_truth"] or " "
            by_pipe[pname]["qids"].append(r["id"])
            by_pipe[pname]["refs"].append(ref)
            by_pipe[pname]["cands"].append(cand)
            by_pipe[pname]["diffs"].append(r.get("difficulty", "?"))

    output = {"by_question": {}, "summary": {}}
    for pname, data in by_pipe.items():
        if not data["cands"]:
            continue
        print(f"Scoring {pname} on {len(data['cands'])} answers...")
        P, R, F1 = bertscore(
            data["cands"], data["refs"],
            lang="en", rescale_with_baseline=True, verbose=False,
        )
        f1_list = F1.tolist()
        for qid, f1, diff in zip(data["qids"], f1_list, data["diffs"]):
            output["by_question"].setdefault(qid, {})[pname] = {
                "f1": round(f1, 4), "difficulty": diff
            }
        avg = sum(f1_list) / len(f1_list)
        by_diff = {}
        for f1, diff in zip(f1_list, data["diffs"]):
            by_diff.setdefault(diff, []).append(f1)
        output["summary"][pname] = {
            "avg_f1": round(avg, 4),
            "n": len(f1_list),
            "by_difficulty": {d: round(sum(v) / len(v), 4) for d, v in by_diff.items()},
        }

    SCORES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n== BERTScore F1 (rescaled) Summary ==")
    print(f"{'Pipeline':<15} {'Avg F1':<10} {'Detail'}")
    for pname in pipeline_names:
        if pname not in output["summary"]:
            continue
        s = output["summary"][pname]
        detail = ", ".join(f"{d}: {v}" for d, v in sorted(s["by_difficulty"].items()))
        print(f"{pname:<15} {s['avg_f1']:<10} {detail}")


if __name__ == "__main__":
    main()