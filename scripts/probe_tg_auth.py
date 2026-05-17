"""Probe TigerGraph auth — find which endpoint + method actually works."""
import os
import sys
import json
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

import requests

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TG_USER = os.getenv("TG_USER", "mishakansha.01@gmail.com")
TG_SECRET = os.getenv("TG_SECRET")

print(f"Host:   {TG_HOST}")
print(f"User:   {TG_USER}")
print(f"Secret: {TG_SECRET[:8]}...{TG_SECRET[-4:]}")
print()

# Test 1: echo (no auth needed, confirms host is reachable)
print("=" * 60)
print("TEST 1: GET /echo (no auth, confirms host)")
print("=" * 60)
try:
    r = requests.get(f"{TG_HOST}/echo", timeout=15)
    print(f"  Status: {r.status_code}")
    print(f"  Body:   {r.text[:300]}")
except Exception as e:
    print(f"  ERROR: {e}")
print()

# Test 2: request token via REST endpoint
print("=" * 60)
print("TEST 2: POST /restpp/requesttoken (json body)")
print("=" * 60)
try:
    r = requests.post(
        f"{TG_HOST}/restpp/requesttoken",
        json={"secret": TG_SECRET, "lifetime": 86400},
        timeout=15,
    )
    print(f"  Status: {r.status_code}")
    print(f"  Body:   {r.text[:500]}")
except Exception as e:
    print(f"  ERROR: {e}")
print()

# Test 3: query vertices with basic auth
print("=" * 60)
print("TEST 3: GET /restpp/graph/SanctionTrace/vertices/Entity (basic auth user/secret)")
print("=" * 60)
try:
    r = requests.get(
        f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity?limit=3",
        auth=(TG_USER, TG_SECRET),
        timeout=30,
    )
    print(f"  Status: {r.status_code}")
    print(f"  Body:   {r.text[:1000]}")
except Exception as e:
    print(f"  ERROR: {e}")
print()

# Test 4: same vertex query but with bearer token first
print("=" * 60)
print("TEST 4: GET token from /api/get_token, then query vertices with Bearer")
print("=" * 60)
try:
    r = requests.post(
        f"{TG_HOST}/api/get_token",
        json={"secret": TG_SECRET, "lifetime": 86400},
        timeout=15,
    )
    print(f"  Token req status: {r.status_code}")
    print(f"  Token req body:   {r.text[:300]}")
    if r.status_code == 200:
        token = r.json().get("token") or r.json().get("results", {}).get("token")
        if token:
            r2 = requests.get(
                f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity?limit=3",
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            print(f"  Query status: {r2.status_code}")
            print(f"  Query body:   {r2.text[:500]}")
except Exception as e:
    print(f"  ERROR: {e}")
print()

print("DONE — paste this output back.")