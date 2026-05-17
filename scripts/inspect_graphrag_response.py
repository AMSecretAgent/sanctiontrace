"""Dump graphrag's full response to see what entities/sources are available."""
import json
import os
import sys
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

import requests

TG_USER = os.getenv("TG_USER", "mishakansha.01@gmail.com")
TG_SECRET = os.getenv("TG_SECRET")

URL = "http://localhost:8000/SanctionTrace/graphrag/answerquestion"
body = {
    "question": "What is trade-based money laundering?",
    "method": "hybrid",
    "method_params": {
        "indices": ["Document", "DocumentChunk", "Entity", "Community"],
        "top_k": 5,
        "num_hops": 2,
        "num_seen_min": 1,
    },
}

print(f"Auth: {TG_USER} / {TG_SECRET[:8]}...")
print("Querying graphrag... (15-20s)")
r = requests.post(URL, json=body, auth=(TG_USER, TG_SECRET), timeout=120)

print(f"\nStatus: {r.status_code}")
print(f"Body length: {len(r.text)} chars")

if r.status_code == 200:
    data = r.json()
    print(f"\nTop-level keys: {list(data.keys())}\n")
    print("=" * 60)
    print("FULL RESPONSE STRUCTURE:")
    print("=" * 60)
    for k, v in data.items():
        if isinstance(v, list):
            print(f"\n{k}: list[{len(v)}]")
            if v:
                print(f"  First item type: {type(v[0]).__name__}")
                if isinstance(v[0], dict):
                    print(f"  First item keys: {list(v[0].keys())}")
                    print(f"  First item (first 800 chars):")
                    print("  " + json.dumps(v[0], indent=2, default=str)[:800].replace("\n", "\n  "))
        elif isinstance(v, dict):
            print(f"\n{k}: dict with keys {list(v.keys())}")
        else:
            preview = str(v)[:300]
            print(f"\n{k}: {type(v).__name__} -> {preview}")
    print("\n\n" + "=" * 60)
    print("DUMPING FULL JSON (first 10000 chars):")
    print("=" * 60)
    print(json.dumps(data, indent=2, default=str)[:10000])
else:
    print(f"Body: {r.text[:2000]}")