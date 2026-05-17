"""
copilot/sanctions_matcher.py — Fuzzy-match entity names against the OFAC SDN list.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

PROJ_ROOT = Path(__file__).resolve().parent.parent
SDN_CSV = PROJ_ROOT / "data" / "raw" / "sdn.csv"

# Standard OFAC SDN.CSV columns (no header in the file)
SDN_COLUMNS = [
    "ent_num", "SDN_Name", "SDN_Type", "Program",
    "Title", "Call_Sign", "Vess_Type", "Tonnage",
    "GRT", "Vess_Flag", "Vess_Owner", "Remarks",
]


@lru_cache(maxsize=1)
def _load_sdn():
    df = pd.read_csv(SDN_CSV, header=None, names=SDN_COLUMNS, na_values=["-0-", "-0- "])
    df["SDN_Name_clean"] = df["SDN_Name"].astype(str).str.upper().str.strip()
    return df


def match_entity(query: str, threshold: int = 80, limit: int = 3):
    """
    Fuzzy-match a name against the OFAC SDN list.

    Args:
        query: Entity name to check.
        threshold: 0-100, minimum fuzzy match score.
        limit: Max results to return.

    Returns:
        List of dicts: {name, score, program, type, sdn_number, remarks}
    """
    if not query or not query.strip():
        return []

    df = _load_sdn()
    q = query.upper().strip()

    matches = process.extract(
        q,
        df["SDN_Name_clean"].tolist(),
        scorer=fuzz.token_set_ratio,
        limit=limit,
        score_cutoff=threshold,
    )

    results = []
    for name, score, idx in matches:
        row = df.iloc[idx]
        results.append({
            "name": row["SDN_Name"],
            "score": int(score),
            "program": row["Program"] if pd.notna(row["Program"]) else "—",
            "type": row["SDN_Type"] if pd.notna(row["SDN_Type"]) else "—",
            "sdn_number": int(row["ent_num"]) if pd.notna(row["ent_num"]) else None,
            "remarks": row["Remarks"] if pd.notna(row["Remarks"]) else None,
        })
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("OFAC SDN Fuzzy Matcher — Self Test")
    print("=" * 60)
    tests = [
        "Anglo Caribbean Co",
        "Banco Nacional Cuba",
        "John Doe",
        "Vladimir Putin",
        "Anonymous Holdings Ltd",
        "BANCO NACIONAL DE CUBA",
        "ROSNEFT",
        "Specially Designated Nationals",
    ]
    for q in tests:
        results = match_entity(q, threshold=75)
        print(f"\n'{q}':")
        if not results:
            print("  → No matches above 75% threshold")
        for r in results:
            print(f"  [{r['score']}%] {r['name']} · {r['program']} · {r['type']}")