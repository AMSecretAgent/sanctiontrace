"""Find which request format /restpp/requesttoken accepts."""
import os
import sys
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))
from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

import requests

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TG_SECRET = os.getenv("TG_SECRET")

print(f"Secret: {TG_SECRET[:8]}...{TG_SECRET[-4:]}\n")

# Variant A: GET with query params
print("=" * 60)
print("A: GET /restpp/requesttoken?secret=...&lifetime=...")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/restpp/requesttoken",
    params={"secret": TG_SECRET, "lifetime": 86400},
    timeout=15,
)
print(f"  Status: {r.status_code}")
print(f"  Body:   {r.text[:400]}\n")

# Variant B: POST with form data (not JSON)
print("=" * 60)
print("B: POST /restpp/requesttoken with form data")
print("=" * 60)
r = requests.post(
    f"{TG_HOST}/restpp/requesttoken",
    data={"secret": TG_SECRET, "lifetime": 86400},
    timeout=15,
)
print(f"  Status: {r.status_code}")
print(f"  Body:   {r.text[:400]}\n")

# Variant C: POST with JSON including graph name
print("=" * 60)
print("C: POST /restpp/requesttoken with JSON including 'graph'")
print("=" * 60)
r = requests.post(
    f"{TG_HOST}/restpp/requesttoken",
    json={"secret": TG_SECRET, "graph": "SanctionTrace", "lifetime": 86400},
    timeout=15,
)
print(f"  Status: {r.status_code}")
print(f"  Body:   {r.text[:400]}\n")

# Variant D: GET at /requesttoken without /restpp prefix
print("=" * 60)
print("D: GET /requesttoken (no /restpp prefix)")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/requesttoken",
    params={"secret": TG_SECRET, "lifetime": 86400},
    timeout=15,
)
print(f"  Status: {r.status_code}")
print(f"  Body:   {r.text[:400]}\n")

print("DONE.")