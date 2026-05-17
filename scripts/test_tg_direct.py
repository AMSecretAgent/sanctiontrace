"""Direct TG REST query using the apiToken from graphrag's config."""
import json
import requests

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJtaXNoYWthbnNoYS4wMUBnbWFpbC5jb20iLCJpYXQiOjE3Nzg4Njk0MjEsImV4cCI6MTc4MTQ2MTQyNiwiaXNzIjoiVGlnZXJHcmFwaCJ9.UpKPO6iL4_mMBsV3S4PuOHmtDOxYSUXJBtjN3uNN1-E"

HEADERS = {"Authorization": f"Bearer {TOKEN}"}

print("Testing direct TG REST with Bearer token...\n")

# Test 1: vertex count
print("=" * 60)
print("TEST A: Entity vertex count")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity",
    headers=HEADERS,
    params={"limit": 1},
    timeout=30,
)
print(f"Status: {r.status_code}")
print(f"Body (first 800 chars): {r.text[:800]}\n")

# Test 2: sample of 5 entities
print("=" * 60)
print("TEST B: First 5 Entity vertices (full data)")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity",
    headers=HEADERS,
    params={"limit": 5},
    timeout=30,
)
print(f"Status: {r.status_code}")
if r.status_code == 200:
    data = r.json()
    results = data.get("results", [])
    print(f"Returned: {len(results)} vertices")
    print(f"Sample (first 2):")
    for v in results[:2]:
        print(json.dumps(v, indent=2, default=str)[:600])
        print()
else:
    print(r.text[:500])

# Test 3: all vertex types
print("=" * 60)
print("TEST C: List all vertex types")
print("=" * 60)
r = requests.get(
    f"{TG_HOST}/gsqlserver/gsql/schema",
    headers=HEADERS,
    params={"graph": "SanctionTrace"},
    timeout=30,
)
print(f"Status: {r.status_code}")
if r.status_code == 200:
    schema = r.json()
    if isinstance(schema, dict):
        vtypes = schema.get("VertexTypes", [])
        print(f"Vertex types: {[v.get('Name') for v in vtypes]}")
        etypes = schema.get("EdgeTypes", [])
        print(f"Edge types:   {[e.get('Name') for e in etypes]}")
    else:
        print(str(schema)[:500])
else:
    print(r.text[:500])