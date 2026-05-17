"""Pre-cache the 8 demo topics so the dashboard loads them instantly."""
import json
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from copilot.graph_explorer import build_neighborhood

TOPICS = [
    "money-laundering", "ofac", "iran", "sanctions",
    "sanctions-violations", "gold-laundering-scheme",
    "fincen-114", "additional-sanctions-lists",
]

cache = {}
for topic in TOPICS:
    print(f"⏳ Caching '{topic}'...")
    t0 = time.time()
    g = build_neighborhood(topic)
    if g:
        cache[topic] = g
        print(f"   ✓ {len(g['nodes'])} nodes · {len(g['edges'])} edges · {time.time()-t0:.1f}s")
    else:
        print(f"   ✗ no data")

OUT = PROJ_ROOT / "data" / "processed" / "graph_cache.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(cache, indent=2, default=str), encoding="utf-8")
print(f"\n✅ Saved {len(cache)} topics to {OUT}")