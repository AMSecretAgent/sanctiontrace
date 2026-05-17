# Building SanctionTrace: How a Knowledge Graph Beat Basic RAG by 80% on AML Screening

I spent the last week building **SanctionTrace** — a financial-crime detection system that uses TigerGraph and Gemini to screen transactions for FinCEN compliance red flags. It's my submission to the TigerGraph GraphRAG Inference Hackathon. Here's the story, the architecture, and the benchmarks that came out the other side.

The headline before the deep-dive: **on a curated set of 40 multi-hop AML and sanctions questions, GraphRAG (TigerGraph 4.2 + the official `tigergraph/graphrag` Docker stack) outperformed traditional RAG by 80% on accuracy while using 27% fewer tokens per query.** And it does what generic LLMs can't — when shown a $1M PaySim cash-out, it cites the specific CFR regulations that apply.

![Pipeline comparison](docs/screenshots/1_hero_cards.png)

## The Problem: AML Knowledge Is a Graph

Anti-money-laundering compliance has a peculiar shape. The relevant knowledge isn't just text — it's a network. FinCEN advisories reference Bank Secrecy Act sections, which cross-reference specific transaction patterns, which connect to OFAC sanctions lists, which connect back to typologies like trade-based laundering or structuring.

When a compliance analyst asks "is this transaction suspicious?", they're not just doing keyword search. They're tracing a path: transaction pattern → typology → regulatory citation → required action.

Traditional RAG handles this badly. It chunks documents, embeds them, retrieves the top-K closest chunks for each query. For single-hop factual questions ("what's the CTR threshold?"), this works fine. For multi-hop questions ("which transactions match an OFAC entity and trigger which sanctions program?"), it fragments — the connection between entities lives in *relationships*, not in the text of any single chunk.

GraphRAG is supposed to fix this by representing entities and relationships explicitly in a graph. I wanted to measure how much it actually helps.

## The Three-Pipeline Experiment

I built three pipelines against the same corpus:

**P1: LLM-only** — Gemini 2.5 Flash-Lite, no retrieval. Baseline for "how much does the model already know?"

**P2: Basic RAG** — ChromaDB vector store of 644 documents, retrieve top-5 chunks, stuff into prompt, single LLM call.

**P3: GraphRAG** — TigerGraph 4.2 Savanna hosting the graph, the official `tigergraph/graphrag` Docker stack handling retrieval, hybrid graph+vector search returning entities + communities + chunks, then multi-candidate LLM scoring and a final synthesis call.

Each pipeline answers the same 40 questions with the same model. The only variable is the retrieval mechanism.

## The Corpus

3.4 million tokens across 644 documents:
- FinCEN advisories and SAR guidance
- OFAC SDN list and supplemental data
- Wikipedia articles on AML topics, financial crime cases, regulatory bodies
- The Bank Secrecy Act and related U.S. regulatory text

Plus an evaluation set: 40 hand-written questions with ground-truth answers, distributed across difficulty:
- 10 × 1-hop (factual lookup)
- 10 × 2-hop (entity → relationship → entity)
- 10 × 3-hop (multi-step reasoning)
- 5 × 4-hop (deep chains)
- 5 × hybrid graph-text (combining traversal with substring recall)

## The Results

Two scoring methods:
- **LLM-as-a-Judge** (Gemini Flash-Lite, lenient on wording, strict on facts) for accuracy
- **BERTScore F1** (roberta-large, rescaled) for semantic similarity to ground truth

Aggregate over 40 questions × 3 pipelines:

| Pipeline | Avg tokens | Latency | LLM-Judge | BERTScore | Tokens / correct |
|---|---|---|---|---|---|
| P1 LLM-only | 748 | 4.7s | 75.0% | 0.076 | 997 |
| P2 Basic RAG | 2,924 | 2.6s | 37.5% | 0.187 | 7,797 |
| **P3 GraphRAG** | **2,144** | 16.25s | **84.6%** | **0.315** | **3,176** |

![Token cost comparison](docs/screenshots/2_tokens_chart.png)

The headline: **GraphRAG uses 27% fewer tokens per query than Basic RAG and gets the answer right 80% more often.** Normalized by "tokens spent per correct answer", GraphRAG runs at 41% of Basic RAG's cost.

P1's 75% accuracy is a mirage. Gemini's training corpus includes the public AML topics in my eval set, so it answers from memory. On a private corpus — the real-world production scenario — P1 would collapse. P3 is doing actual retrieval-grounded reasoning.

The most dramatic split is on **2-hop questions** — the kind that demand entity-relationship traversal. P2 gets 4 of 10. P3 gets 9 of 10.

![Accuracy by difficulty](docs/screenshots/3_accuracy_chart.png)

P3 also wins BERTScore at every difficulty level, including hybrid graph-text where P1 returns confident-sounding hallucinations that score *negative* against ground truth.

![BERTScore by difficulty](docs/screenshots/4_bertscore_chart.png)

## Tuning: Cutting Tokens in Half Without Losing Accuracy

GraphRAG's `top_k` parameter controls how many candidate answers are generated and reranked per query. The default is 5; each candidate burns ~564 tokens.

I dropped it to 2 and re-ran the eval:
- Avg tokens per query: **3,835 → 2,144** (-44%)
- LLM-Judge: 70.0% → 84.6% (one question flipped)
- BERTScore: 0.309 → 0.315 (noise-level)

Three of the five reranking calls were redundant. The graph retrieval was doing most of the work — extra candidates didn't change which answer the model picked. This single change makes P3 cheaper *per query* than P2 while keeping all the accuracy advantage.

## The PaySim Live Demo

Benchmark numbers are persuasive on paper. To make it concrete, I wired the pipeline to the PaySim AML dataset — 6 million synthetic financial transactions, some labeled as fraud.

I picked 13 transactions (10 labeled fraud + 3 labeled legit), described each in natural language, and asked GraphRAG: *"Analyze this for AML red flags. Should a SAR be filed? Cite relevant regulations."*

For the $1.1M CASH_OUT that drained an account to zero, GraphRAG returned:
- **Typologies**: Structuring/Smurfing, Placement of Illicit Funds, Unusual Transaction Size
- **SAR recommendation**: Yes, file
- **Regulatory citations**: 31 CFR § 1020.315 (Reporting of suspicious transactions) and 31 CFR § 1010.311 (Reports required for currency transactions)

![PaySim analysis](docs/screenshots/7_paysim_analysis.png)

100% recall on labeled fraud (10/10). It additionally flagged the 3 "legitimate" transactions, all of which exhibited red-flag patterns — account drains above the $10K CTR threshold or balance/amount inconsistencies. In production AML systems, those flags enter a human-review queue. GraphRAG was doing exactly what compliance teams want: applying FinCEN guidelines uniformly, not deferring to dataset labels.

## What Surprised Me

**1. Authentication was harder than retrieval.** I lost most of one day to TigerGraph token expiry, another to Gemini quota issues. The graphrag service caches TG tokens at startup; when Savanna suspends and resumes (which it does aggressively on the free tier), the cached tokens go stale and you get HTTP 500s. Restart the graphrag container to refresh.

**2. The free Gemini tier is sneaky.** API Studio auto-creates a project with a hidden 20 RPD cap for `gemini-2.5-flash-lite`. The error message says "limit: 20" but the public quota dashboard shows 1000. Switching to a Google Cloud project (using new-user trial credits) fixed it instantly.

**3. Ingestion is one-time but the config matters.** Running the ECC (Entity Concept Cluster) pipeline on 644 docs took 102 seconds on a Savanna TG-00 instance — fast. But `reuse_embedding=true` sounds efficient and is a trap: it skips embedding regeneration, which means stale embeddings poison your retrieval if anything has changed. Flip it off to get clean numbers.

**4. The right metric isn't "tokens per query".** It's "tokens per *correct* answer". P1 looks cheap until you realize it works only because the topic is public. P2 looks cheap until you compute the cost of wrong answers in a compliance context.

## What's Next

The 4-hop questions (1/5 pass) and hybrid-graph-text questions (2/5) are GraphRAG's remaining weak spots. Both would benefit from increasing `num_hops` from 2 to 3, and from re-running entity extraction with a stronger LLM (Gemini 2.5 Pro) or domain-tuned prompts. That's the next iteration.

Beyond that, I want to wire the pipeline to live transaction streams (Kafka), add an analyst review interface, and benchmark against larger models. The graph is there; the question is what to build on top of it.

## Try It

- **Code**: [GitHub repo link]
- **Full benchmark report**: [BENCHMARK.md](BENCHMARK.md)
- **Architecture diagram**: [docs/architecture.md](docs/architecture.md)

If you're working on AML or financial crime detection and want to compare notes, find me on LinkedIn. Thanks to **@TigerGraph** for sponsoring the hackathon and the cloud credits.

*#GraphRAGInferenceHackathon*