"""Test edge queries + find AML-themed entities for the viz."""
import json
import requests

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJtaXNoYWthbnNoYS4wMUBnbWFpbC5jb20iLCJpYXQiOjE3Nzg4Njk0MjEsImV4cCI6MTc4MTQ2MTQyNiwiaXNzIjoiVGlnZXJHcmFwaCJ9.UpKPO6iL4_mMBsV3S4PuOHmtDOxYSUXJBtjN3uNN1-E"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

# Test 1: Schema via different endpoint
print("=" * 60)
print("TEST 1: Schema via /restpp/endpoints/SanctionTrace")
print("=" * 60)
r = requests.get(f"{TG_HOST}/restpp/endpoints/SanctionTrace", headers=HEADERS, timeout=20)
print(f"Status: {r.status_code}")
print(f"Body (first 1500): {r.text[:1500]}\n")

# Test 2: Edges out of a known entity (try common edge type names)
print("=" * 60)
print("TEST 2: All edges out of 'investment' entity (no type filter)")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/restpp/graph/SanctionTrace/edges/Entity/investment",
    headers=HEADERS,
    timeout=30,
)
print(f"Status: {r.status_code}")
if r.status_code == 200:
    data = r.json()
    results = data.get("results", [])
    print(f"Returned: {len(results)} edges")
    if results:
        print("First 2 edges:")
        for e in results[:2]:
            print(json.dumps(e, indent=2, default=str)[:500])
            print()
else:
    print(f"Body: {r.text[:500]}\n")

# Test 3: Search for AML-themed entities — get more vertices
print("=" * 60)
print("TEST 3: Pull 200 entities, list ids that look AML-relevant")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity",
    headers=HEADERS,
    params={"limit": 200},
    timeout=60,
)
if r.status_code == 200:
    data = r.json()
    results = data.get("results", [])
    print(f"Returned: {len(results)} entities")
    aml_keywords = ["launder", "money", "sanction", "ofac", "fincen", "fraud",
                    "terror", "drug", "cartel", "shell", "bsa", "kyc",
                    "suspicious", "trade", "structur", "smurf", "tbml", "sar",
                    "cuba", "iran", "russia", "north korea"]
    matches = []
    for v in results:
        vid = v.get("v_id", "").lower()
        if any(k in vid for k in aml_keywords):
            matches.append(v.get("v_id"))
    print(f"\nAML-relevant entity IDs ({len(matches)}):")
    for m in matches[:30]:
        print(f"  - {m}")
else:
    print(f"Status: {r.status_code}")