"""
Probe graphrag configs to find a faster setup that doesn't hurt answer quality.
"""
import json
import os
import sys
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

PROJ_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJ_ROOT / ".env"

if not ENV_PATH.exists():
    sys.exit(f"ERROR: .env not found at {ENV_PATH}")

load_dotenv(ENV_PATH)

TG_USER = os.getenv("TG_USER")
TG_SECRET = os.getenv("TG_SECRET")

if not TG_USER or not TG_SECRET:
    sys.exit(
        "ERROR: TG_USER or TG_SECRET missing from .env\n"
        f"Check {ENV_PATH} — the variable names must be exactly 'TG_USER' and 'TG_SECRET'."
    )

URL = "http://localhost:8000/SanctionTrace/graphrag/answerquestion"
AUTH = (TG_USER, TG_SECRET)

TEST_QUESTIONS = [
    "What are the recordkeeping requirements under 31 CFR 1010.410 for funds transfers?",
    "Which FinCEN advisory discusses the gold laundering scheme connecting Mayak to U.S. electronics suppliers?",
    "Under what conditions must a financial institution file a SAR for a structuring transaction?",
    "What sanctions programs target Russian elites under Executive Order 14024?",
    "How does the BSA define 'currency transaction' and what triggers a CTR filing?",
]

CONFIGS = [
    {
        "label": "BASELINE (current)",
        "params": {"indices": ["Document", "DocumentChunk", "Entity", "Community"], "top_k": 2, "num_hops": 2, "num_seen_min": 1},
    },
    {
        "label": "num_hops=1",
        "params": {"indices": ["Document", "DocumentChunk", "Entity", "Community"], "top_k": 2, "num_hops": 1, "num_seen_min": 1},
    },
    {
        "label": "lean indices (Entity + DocumentChunk)",
        "params": {"indices": ["Entity", "DocumentChunk"], "top_k": 2, "num_hops": 2, "num_seen_min": 1},
    },
    {
        "label": "lean indices + num_hops=1",
        "params": {"indices": ["Entity", "DocumentChunk"], "top_k": 2, "num_hops": 1, "num_seen_min": 1},
    },
]


def run_query(question, params):
    body = {"question": question, "method": "hybrid", "method_params": params}
    t0 = time.perf_counter()
    try:
        r = requests.post(URL, json=body, auth=AUTH, timeout=120)
        elapsed = time.perf_counter() - t0
        if r.status_code != 200:
            return {"elapsed": elapsed, "error": f"HTTP {r.status_code}: {r.text[:150]}", "response": "", "n_retrieved": 0}
        data = r.json()
        return {
            "elapsed": elapsed,
            "response": data.get("response", "") or "",
            "n_retrieved": len(data.get("retrieved", []) or []),
            "error": None,
        }
    except Exception as e:
        return {"elapsed": time.perf_counter() - t0, "error": str(e)[:150], "response": "", "n_retrieved": 0}


print("=" * 80)
all_results = {}
for cfg in CONFIGS:
    print(f"\n>>> CONFIG: {cfg['label']}")
    results = []
    for i, q in enumerate(TEST_QUESTIONS, 1):
        print(f"  Q{i} ...", end="", flush=True)
        res = run_query(q, cfg["params"])
        if res["error"]:
            print(f" ✗ {res['error']}")
        else:
            print(f" {res['elapsed']:5.2f}s · {len(res['response']):>5} chars · {res['n_retrieved']} retrieved")
        results.append({"question": q, **res})
    valid = [r for r in results if not r["error"]]
    if valid:
        avg_lat = sum(r["elapsed"] for r in valid) / len(valid)
        avg_len = sum(len(r["response"]) for r in valid) / len(valid)
        print(f"  ── avg: {avg_lat:.2f}s · {avg_len:.0f} chars · {len(valid)}/{len(TEST_QUESTIONS)} ok")
    all_results[cfg["label"]] = results

print()
print("=" * 80)
print(f"{'Config':<42} {'Avg latency':>14} {'Avg resp':>12}")
print("=" * 80)
for label, results in all_results.items():
    valid = [r for r in results if not r["error"]]
    if valid:
        avg_lat = sum(r["elapsed"] for r in valid) / len(valid)
        avg_len = sum(len(r["response"]) for r in valid) / len(valid)
        print(f"{label:<42} {avg_lat:>12.2f}s {avg_len:>10.0f} c")
    else:
        print(f"{label:<42} {'ALL FAILED':>26}")

out_path = PROJ_ROOT / "eval" / "config_probe_results.json"
out_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
print(f"\n✓ Full responses saved to {out_path}")