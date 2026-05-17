"""Quick LLM-judge for the top_k=1 subset to confirm accuracy holds."""
import json, time, os, sys
from pathlib import Path
PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))
from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

import google.generativeai as genai
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash-lite")

INPUT = PROJ_ROOT / "eval" / "results_topk1_subset.json"
OUTPUT = PROJ_ROOT / "eval" / "scores_topk1_subset.json"

PROMPT = """You are a strict but fair evaluator for an AML compliance Q&A system.

Question: {question}

Ground truth: {gt}

Model answer: {ans}

Did the model answer correctly? Be lenient on wording but strict on facts. Respond with EXACTLY this format on one line:
VERDICT: PASS or FAIL
REASON: <one short sentence>
"""

def main():
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    results = data.get("results", [])
    scores = []
    for i, r in enumerate(results):
        prompt = PROMPT.format(question=r["question"], gt=r["ground_truth"], ans=r["answer"])
        try:
            resp = model.generate_content(prompt)
            text = resp.text
            passed = "VERDICT: PASS" in text.upper()
            reason = ""
            for line in text.split("\n"):
                if line.upper().startswith("REASON:"):
                    reason = line.split(":", 1)[1].strip()
                    break
            scores.append({"id": r["id"], "difficulty": r["difficulty"], "passed": passed, "reason": reason})
            print(f"[{i+1}/{len(results)}] {r['id']} -> {'PASS' if passed else 'FAIL'}")
        except Exception as e:
            print(f"[{i+1}/{len(results)}] ERROR: {e}")
            scores.append({"id": r["id"], "difficulty": r["difficulty"], "passed": None, "reason": str(e)})
        time.sleep(4.5)

    OUTPUT.write_text(json.dumps({"scores": scores}, indent=2, ensure_ascii=False), encoding="utf-8")
    n_pass = sum(1 for s in scores if s["passed"])
    print(f"\n=== Top_k=1 subset: {n_pass}/{len(scores)} PASS ===")

if __name__ == "__main__":
    main()