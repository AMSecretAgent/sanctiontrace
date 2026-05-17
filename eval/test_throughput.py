"""
eval/test_throughput.py — Measure GraphRAG throughput under concurrent load.
Uses pipeline3.run() directly so the request body matches what works.
"""
import concurrent.futures
import sys
import time
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

from pipelines.pipeline3_graphrag import run

TEST_QUERIES = [
    "What is the FinCEN CTR threshold and how is it administered?",
    "What does FinCEN guidance say about Trade-Based Money Laundering red flags?",
    "How does the Bank Secrecy Act relate to FinCEN and what filings does it require?",
    "What is the OFAC SDN list and which sanctions programs does it cover?",
    "What are typologies of smurfing and structuring in AML compliance?",
]


def query_one(query):
    t0 = time.perf_counter()
    run(query, top_k=2)
    return time.perf_counter() - t0


def main():
    print("=" * 60)
    print("Throughput Test — 5 concurrent GraphRAG queries")
    print("=" * 60)

    print("\n[Baseline] Single query for reference...")
    seq_latency = query_one(TEST_QUERIES[0])
    print(f"  Single query: {seq_latency:.1f}s")

    print("\n[Test] 5 queries in parallel (ThreadPoolExecutor)...")
    t0 = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        latencies = list(ex.map(query_one, TEST_QUERIES))
    total_wall = time.perf_counter() - t0

    for i, lat in enumerate(latencies):
        print(f"  Query {i+1}: {lat:.1f}s")

    seq_total = sum(latencies)
    speedup = seq_total / total_wall if total_wall else 0
    throughput = len(latencies) / total_wall if total_wall else 0

    print(f"\n=== Summary ===")
    print(f"  Total wall time (parallel):  {total_wall:.1f}s")
    print(f"  Sequential would be:          {seq_total:.1f}s")
    print(f"  Speedup:                      {speedup:.2f}x")
    print(f"  Throughput:                   {throughput:.3f} queries/sec")
    print(f"  Avg individual latency:       {sum(latencies)/len(latencies):.1f}s")


if __name__ == "__main__":
    main()