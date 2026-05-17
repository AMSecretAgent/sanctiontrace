"""Test that we can query TigerGraph directly via pyTigerGraph."""
import os
import sys
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

from pyTigerGraph import TigerGraphConnection

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TG_SECRET = os.getenv("TG_SECRET")

print(f"Host:   {TG_HOST}")
print(f"Secret: {TG_SECRET[:10]}...{TG_SECRET[-4:]}")
print()

print("Connecting...")
conn = TigerGraphConnection(host=TG_HOST, graphname="SanctionTrace")
token_resp = conn.getToken(TG_SECRET, lifetime=86400)
print(f"Token obtained: {str(token_resp)[:80]}...")
print()

print("Vertex types in graph:")
for vt in conn.getVertexTypes():
    count = conn.getVertexCount(vt)
    print(f"  {vt}: {count:,} vertices")

print("\nEdge types:")
for et in conn.getEdgeTypes():
    print(f"  - {et}")