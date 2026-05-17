"""
paysim/screen_transactions.py

Select a mix of suspicious + control PaySim transactions, format each as
natural language, send to GraphRAG for FinCEN red flag analysis, cache results.

Run once Ã¢â‚¬â€ the dashboard reads from the cached JSON.

Usage:
    python paysim/screen_transactions.py
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

PROJ_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJ_ROOT / ".env")
sys.path.insert(0, str(PROJ_ROOT))
from pipelines.pipeline3_graphrag import run

PAYSIM_CSV = PROJ_ROOT / "data" / "raw" / "paysim.csv"
OUTPUT = PROJ_ROOT / "eval" / "paysim_screening.json"

N_FRAUD = 10
N_LEGIT = 3
RATE_LIMIT_SECONDS = 30  # between graphrag calls


def format_transaction(row):
    """Turn a PaySim row into a natural language description."""
    sender_drained = (row["newbalanceOrig"] == 0 and row["oldbalanceOrg"] > 0)
    receiver_was_empty = (row["oldbalanceDest"] == 0)
    receiver_immediately_drained = (
        row["newbalanceDest"] == 0 and row["oldbalanceDest"] == 0 and row["amount"] > 0
    )

    desc = (
        f"A {row['type']} transaction of ${row['amount']:,.2f} "
        f"from account {row['nameOrig']} to account {row['nameDest']}. "
        f"Sender's balance went from ${row['oldbalanceOrg']:,.2f} "
        f"to ${row['newbalanceOrig']:,.2f}. "
        f"Receiver's balance went from ${row['oldbalanceDest']:,.2f} "
        f"to ${row['newbalanceDest']:,.2f}."
    )

    flags = []
    if sender_drained:
        flags.append("the sender's account was completely drained")
    if receiver_was_empty:
        flags.append("the receiver's account had a zero balance before this transaction")
    if receiver_immediately_drained:
        flags.append("the receiver did not retain the transferred funds")
    if row["amount"] > 10000:
        flags.append(f"the amount of ${row['amount']:,.2f} exceeds the FinCEN $10,000 CTR threshold")

    if flags:
        desc += " Observed patterns: " + "; ".join(flags) + "."

    return desc


def build_query(transaction_desc):
    return (
        "You are an AML compliance analyst. Analyze this transaction against FinCEN "
        "guidance and identify any red flags that apply. Specifically address: "
        "(1) which money laundering typologies or warning signs are present, "
        "(2) whether a Suspicious Activity Report (SAR) should be filed, "
        "(3) any relevant regulatory citations.\n\n"
        f"Transaction: {transaction_desc}"
    )


def select_transactions(csv_path):
    """Stream PaySim and sample fraud + legit transactions."""
    print(f"Streaming {csv_path}...")
    fraud_pool = []
    legit_pool = []

    for chunk in pd.read_csv(csv_path, chunksize=200_000):
        for _, row in chunk[chunk["isFraud"] == 1].iterrows():
            fraud_pool.append(row.to_dict())
            if len(fraud_pool) >= N_FRAUD * 3:
                break
        legit_sample = chunk[chunk["isFraud"] == 0].sample(
            n=min(2, len(chunk)), random_state=42
        )
        for _, row in legit_sample.iterrows():
            legit_pool.append(row.to_dict())
        if len(fraud_pool) >= N_FRAUD * 3 and len(legit_pool) >= N_LEGIT * 3:
            break

    import random
    random.seed(42)
    fraud_sel = random.sample(fraud_pool, min(N_FRAUD, len(fraud_pool)))
    legit_sel = random.sample(legit_pool, min(N_LEGIT, len(legit_pool)))
    selected = fraud_sel + legit_sel
    random.shuffle(selected)
    return pd.DataFrame(selected)


def main():
    print("=" * 70)
    print("PaySim Live Screening Ã¢â‚¬â€ GraphRAG Demo")
    print("=" * 70)

    existing_screenings = []
    if OUTPUT.exists():
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        existing_screenings = existing.get("screenings", [])
        print(f"Resuming: {len(existing_screenings)} already done")

    done_ids = {s["txn_id"] for s in existing_screenings}

    txns = select_transactions(PAYSIM_CSV)
    print(f"Selected {len(txns)} transactions for screening")
    print(f"  {sum(txns['isFraud'])} fraud + {sum(1 - txns['isFraud'])} legit")

    screenings = list(existing_screenings)

    for i, (_, row) in enumerate(txns.iterrows()):
        txn_id = f"txn_{i:03d}"
        if txn_id in done_ids:
            continue

        label = "Ã°Å¸Å¡Â¨ FRAUD" if row["isFraud"] else "Ã¢Å“â€¦ LEGIT"
        print(f"\n[{i+1}/{len(txns)}] {txn_id} Ã¢â‚¬â€ {row['type']} "
              f"${row['amount']:,.2f} ({label})")

        desc = format_transaction(row)
        query = build_query(desc)

        try:
            result = run(query, top_k=2)
            screenings.append({
                "txn_id": txn_id,
                "transaction": {
                    "step": int(row["step"]),
                    "type": row["type"],
                    "amount": float(row["amount"]),
                    "nameOrig": row["nameOrig"],
                    "nameDest": row["nameDest"],
                    "oldbalanceOrg": float(row["oldbalanceOrg"]),
                    "newbalanceOrig": float(row["newbalanceOrig"]),
                    "oldbalanceDest": float(row["oldbalanceDest"]),
                    "newbalanceDest": float(row["newbalanceDest"]),
                    "isFraud": int(row["isFraud"]),
                    "isFlaggedFraud": int(row["isFlaggedFraud"]),
                },
                "description": desc,
                "query": query,
                "graphrag_answer": result.get("answer", ""),
                "total_tokens": result.get("total_tokens", 0),
                "latency_seconds": result.get("latency_seconds", 0),
            })

            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            OUTPUT.write_text(
                json.dumps({"screenings": screenings}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            print(f"  Ã¢â€ â€™ {result.get('latency_seconds', 0):.1f}s Ã‚Â· "
                  f"{result.get('total_tokens', 0)} tokens")

        except Exception as e:
            print(f"  Ã¢Å“â€” ERROR: {e}")
            continue

        time.sleep(RATE_LIMIT_SECONDS)

    print(f"\nDone. {len(screenings)} screenings saved to {OUTPUT}")


if __name__ == "__main__":
    main()