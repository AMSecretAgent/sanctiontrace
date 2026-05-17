"""
eval/score_llm_judge.py — LLM-as-a-Judge scoring.

Reads eval/results.json, scores each predicted answer vs ground_truth using
Gemini 2.5 Flash-Lite. Writes verdicts to eval/scores.json.

Bonus criterion: ≥90% pass rate across all questions.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import google.generativeai as genai

API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY missing from .env")
genai.configure(api_key=API_KEY)

MODEL_NAME = "gemini-2.5-flash-lite"
INTER_CALL_DELAY = 4.5  # 15 RPM headroom

PROJ_ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = PROJ_ROOT / "eval" / "results.json"
SCORES_PATH = PROJ_ROOT / "eval" / "scores.json"

JUDGE_PROMPT = """You are evaluating answers to questions about financial crime, sanctions, and AML compliance.

Given the question, ground truth, and predicted answer, decide if the predicted answer is CORRECT.

CRITERIA:
- PASS if the predicted answer captures the key facts from the ground truth, even if wording differs.
- PASS if the predicted answer is partially correct but does not contradict the ground truth on any key fact.
- FAIL if the predicted answer is factually wrong, contradicts the ground truth, says "I don't know" / "I cannot answer", or is empty.
- FAIL if the predicted answer is so vague the verdict cannot be verified.

Be lenient about wording, strict about facts.

Question:
{question}

Ground Truth:
{ground_truth}

Predicted Answer:
{predicted_answer}

Respond on TWO lines, exactly this format:
VERDICT: PASS
REASON: <one short sentence>
"""


def judge_one(question, ground_truth, predicted):
    if not predicted or len(predicted.strip()) < 5:
        return (False, "Empty/trivial answer")
    model = genai.GenerativeModel(MODEL_NAME)
    prompt = JUDGE_PROMPT.format(
        question=question, ground_truth=ground_truth, predicted_answer=predicted
    )
    try:
        response = model.generate_content(prompt)
        text = (response.text or "").strip()
    except Exception as e:
        return (False, f"Judge error: {str(e)[:120]}")
    verdict_match = re.search(r"VERDICT:\s*(PASS|FAIL)", text, re.IGNORECASE)
    reason_match = re.search(r"REASON:\s*(.+)", text, re.IGNORECASE)
    passed = bool(verdict_match and verdict_match.group(1).upper() == "PASS")
    reason = reason_match.group(1).strip() if reason_match else text[:200]
    return (passed, reason)


def main():
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    scores = json.loads(SCORES_PATH.read_text(encoding="utf-8")) if SCORES_PATH.exists() else {}
    if "by_question" not in scores:
        scores["by_question"] = {}

    pipeline_names = ["p1_llm_only", "p2_basic_rag", "p3_graphrag"]
    for i, r in enumerate(results, 1):
        qid = r["id"]
        if qid not in scores["by_question"]:
            scores["by_question"][qid] = {}
        for pname in pipeline_names:
            if pname in scores["by_question"][qid]:
                continue
            if pname not in r.get("pipelines", {}):
                continue
            pred = r["pipelines"][pname].get("answer", "")
            print(f"  [{i}/{len(results)}] {qid} / {pname} ...", end=" ", flush=True)
            passed, reason = judge_one(r["question"], r["ground_truth"], pred)
            scores["by_question"][qid][pname] = {
                "passed": passed,
                "reason": reason,
                "difficulty": r.get("difficulty", "?"),
            }
            print(f"{'PASS' if passed else 'FAIL'}: {reason[:80]}")
            SCORES_PATH.write_text(json.dumps(scores, indent=2, ensure_ascii=False), encoding="utf-8")
            time.sleep(INTER_CALL_DELAY)

    # Summary
    summary = {p: {"total": 0, "passed": 0, "by_difficulty": {}} for p in pipeline_names}
    for qid, by_pipe in scores["by_question"].items():
        for pname, v in by_pipe.items():
            if pname not in summary:
                continue
            summary[pname]["total"] += 1
            if v["passed"]:
                summary[pname]["passed"] += 1
            d = v.get("difficulty", "?")
            bd = summary[pname]["by_difficulty"].setdefault(d, {"total": 0, "passed": 0})
            bd["total"] += 1
            if v["passed"]:
                bd["passed"] += 1
    scores["summary"] = summary
    SCORES_PATH.write_text(json.dumps(scores, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n== LLM-Judge Summary ==")
    print(f"{'Pipeline':<15} {'Pass Rate':<12} {'Detail'}")
    for pname in pipeline_names:
        s = summary[pname]
        if s["total"] == 0:
            print(f"{pname:<15} (no data)")
            continue
        rate = s["passed"] / s["total"] * 100
        detail = ", ".join(
            f"{d}: {dd['passed']}/{dd['total']}"
            for d, dd in sorted(s["by_difficulty"].items())
        )
        print(f"{pname:<15} {rate:5.1f}% ({s['passed']}/{s['total']})  {detail}")


if __name__ == "__main__":
    main()