"""Query TigerGraph for entity neighborhoods to build viz data — optimized + noise-filtered."""
from pathlib import Path

import requests

PROJ_ROOT = Path(__file__).resolve().parent.parent

TG_HOST = "https://tg-41fa94ff-1870-4b3b-9ad3-bf4da2c5b2a4.tg-2635877100.i.tgcloud.io"
TG_TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJtaXNoYWthbnNoYS4wMUBnbWFpbC5jb20iLCJpYXQiOjE3Nzg4Njk0MjEsImV4cCI6MTc4MTQ2MTQyNiwiaXNzIjoiVGlnZXJHcmFwaCJ9.UpKPO6iL4_mMBsV3S4PuOHmtDOxYSUXJBtjN3uNN1-E"

_session = requests.Session()
_session.headers.update({"Authorization": f"Bearer {TG_TOKEN}"})

# Filter out Treasury website navigation that got ingested as entities
NOISE_PATTERNS = [
    "top-10-reasons", "frequently-asked", "social-security-and-medicare",
    "federal-insurance-office", "treasury-quarterly", "small-businesses",
    "macroeconomic-and-foreign-exchange", "report-fraud", "report-scams",
    "freedom-of-information", "privacy-act", "english-language",
    "performance.gov", "vendor-payment", "frequently-requested-foia",
    "additional-resources", "press-releases", "contact-us",
]


def _is_noise(entity_id):
    return any(p in entity_id for p in NOISE_PATTERNS)


def _get(url, **kwargs):
    return _session.get(url, timeout=30, **kwargs)


def get_entity_info(entity_id):
    r = _get(f"{TG_HOST}/restpp/graph/SanctionTrace/vertices/Entity/{entity_id}")
    if r.status_code != 200:
        return None
    results = r.json().get("results", [])
    return results[0] if results else None


def get_entity_chunks(entity_id, limit=10):
    url = f"{TG_HOST}/restpp/graph/SanctionTrace/edges/Entity/{entity_id}/reverse_CONTAINS_ENTITY"
    r = _get(url, params={"limit": limit})
    if r.status_code != 200:
        return []
    return r.json().get("results", [])


def get_chunk_entities(chunk_id, limit=20):
    url = f"{TG_HOST}/restpp/graph/SanctionTrace/edges/DocumentChunk/{chunk_id}/CONTAINS_ENTITY"
    r = _get(url, params={"limit": limit})
    if r.status_code != 200:
        return []
    return r.json().get("results", [])


def build_neighborhood(center_entity_id, max_chunks=8, max_neighbors=12):
    """2-hop neighborhood: Entity → DocumentChunk → other Entities. Filters out nav noise."""
    nodes = {}
    edges = []

    center_info = get_entity_info(center_entity_id)
    if not center_info:
        return None

    nodes[center_entity_id] = {
        "id": center_entity_id,
        "label": center_entity_id.replace("-", " ").replace("_", " ").title(),
        "description": center_info.get("attributes", {}).get("description", []),
        "type": "center",
    }

    chunks = get_entity_chunks(center_entity_id, limit=max_chunks)
    co_occurrence = {}

    for chunk_edge in chunks:
        chunk_id = chunk_edge.get("to_id")
        if not chunk_id:
            continue
        for oe in get_chunk_entities(chunk_id, limit=15):
            eid = oe.get("to_id")
            if not eid or eid == center_entity_id or _is_noise(eid):
                continue
            co_occurrence[eid] = co_occurrence.get(eid, 0) + 1

    top_neighbors = sorted(co_occurrence.items(), key=lambda x: -x[1])[:max_neighbors]

    for eid, count in top_neighbors:
        nodes[eid] = {
            "id": eid,
            "label": eid.replace("-", " ").replace("_", " ").title(),
            "description": [],
            "type": "neighbor",
            "weight": count,
        }
        edges.append({"from": center_entity_id, "to": eid, "weight": count})

    return {"nodes": list(nodes.values()), "edges": edges, "center": center_entity_id}

GRAPH_CACHE_PATH = PROJ_ROOT / "data" / "processed" / "graph_cache.json"


def build_neighborhood_cached(center_entity_id, **kwargs):
    """Return cached neighborhood if available, else query live."""
    import json as _json
    if GRAPH_CACHE_PATH.exists():
        try:
            cache = _json.loads(GRAPH_CACHE_PATH.read_text(encoding="utf-8"))
            if center_entity_id in cache:
                return cache[center_entity_id]
        except Exception:
            pass
    return build_neighborhood(center_entity_id, **kwargs)

GRAPH_CACHE_PATH = PROJ_ROOT / "data" / "processed" / "graph_cache.json"


def build_neighborhood_cached(center_entity_id, **kwargs):
    """Return cached neighborhood if available, else query live."""
    import json as _json
    if GRAPH_CACHE_PATH.exists():
        try:
            cache = _json.loads(GRAPH_CACHE_PATH.read_text(encoding="utf-8"))
            if center_entity_id in cache:
                return cache[center_entity_id]
        except Exception:
            pass
    return build_neighborhood(center_entity_id, **kwargs)
if __name__ == "__main__":
    import sys
    import time
    entity = sys.argv[1] if len(sys.argv) > 1 else "money-laundering"
    print(f"Building neighborhood for: {entity}")
    t0 = time.time()
    g = build_neighborhood(entity)
    print(f"Took: {time.time() - t0:.1f}s")
    if g:
        print(f"Nodes: {len(g['nodes'])}, Edges: {len(g['edges'])}")
        for n in g['nodes']:
            if n['type'] == 'neighbor':
                print(f"  {n['weight']}x  {n['id']}")