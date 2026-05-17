"""
scripts/precache_case_files.py
Pre-generate the 5 demo case files for video recording.

Run once with the graphrag service up; case_cache.json will be populated
and subsequent loads in the dashboard will be instant.

    python scripts/precache_case_files.py
"""
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(PROJ_ROOT / ".env")

from copilot.case_file_generator import generate_case_file  # noqa: E402


DEMO_CASES = [
    {
        "label": "MEDIUM · PaySim CASH_OUT txn_004",
        "kind": "transaction",
        "payload": {
            "type": "CASH_OUT",
            "amount": 18627.02,
            "nameOrig": "C175961135",
            "nameDest": "C1711105800",
            "oldbalanceOrg": 18627.02,
            "newbalanceOrig": 0.0,
            "oldbalanceDest": 0.0,
            "newbalanceDest": 18627.02,
        },
    },
    {
        "label": "HIGH · TRANSFER to BANCO NACIONAL DE CUBA $250K",
        "kind": "transaction",
        "payload": {
            "type": "TRANSFER",
            "amount": 250000.0,
            "nameOrig": "C12345678",
            "nameDest": "BANCO NACIONAL DE CUBA",
            "oldbalanceOrg": 250000.0,
            "newbalanceOrig": 0.0,
            "oldbalanceDest": 0.0,
            "newbalanceDest": 250000.0,
        },
    },
    {
        "label": "Entity check · BANCO NACIONAL DE CUBA",
        "kind": "entity",
        "payload": "BANCO NACIONAL DE CUBA",
    },
    {
        "label": "Entity check · ROSNEFT",
        "kind": "entity",
        "payload": "ROSNEFT",
    },
    {
        "label": "Scenario · structuring pattern (12 deposits, 4 branches, $108K)",
        "kind": "scenario",
        "payload": (
            "A customer has been making 12 cash deposits between $8,500 and "
            "$9,500 each across 4 different bank branches in 5 days, totaling "
            "$108,000. The customer has no clear source-of-funds documentation."
        ),
    },
]


def _progress(msg):
    print(f"     {msg}")


def _call(kind, payload):
    if kind == "transaction":
        return generate_case_file(transaction=payload, progress=_progress)
    if kind == "entity":
        return generate_case_file(entity_name=payload, progress=_progress)
    if kind == "scenario":
        return generate_case_file(scenario=payload, progress=_progress)
    raise ValueError(f"unknown kind {kind!r}")


def main():
    total = len(DEMO_CASES)
    print(f"Pre-caching {total} demo case files for video recording.\n")
    successes = []
    failures = []
    grand_t0 = time.perf_counter()

    for i, case in enumerate(DEMO_CASES, 1):
        print(f"[{i}/{total}] {case['label']}")
        t0 = time.perf_counter()
        try:
            result = _call(case["kind"], case["payload"])
            elapsed = time.perf_counter() - t0
            from_cache = result.get("from_cache", False)
            tag = "CACHE" if from_cache else "FRESH"
            band = result.get("risk_band", "?")
            score = result.get("risk_score", "?")
            cid = result.get("case_id", "?")
            print(
                f"     [{tag}] {elapsed:6.2f}s · risk={band} ({score}/100) · case_id={cid}\n"
            )
            successes.append(case["label"])
        except Exception as e:
            elapsed = time.perf_counter() - t0
            print(f"     [FAILED] {elapsed:6.2f}s · {type(e).__name__}: {e}\n")
            failures.append((case["label"], str(e)))

    grand_elapsed = time.perf_counter() - grand_t0
    print("=" * 70)
    print(f"Done in {grand_elapsed:.1f}s · {len(successes)} ok · {len(failures)} failed")
    if failures:
        print("\nFailures:")
        for label, err in failures:
            print(f"  - {label}: {err}")
        sys.exit(1)
    print("All demo cases cached. Dashboard will return them instantly on demo.")


if __name__ == "__main__":
    main()