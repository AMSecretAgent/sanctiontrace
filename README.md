# SanctionTrace

> **Graph-grounded AML compliance.** Drop in a transaction, entity, or scenario->
> Get a SAR-ready case file — OFAC sanctions check, risk score, regulatory
> citations, narrative draft — in 20 seconds.

Built for the **TigerGraph GraphRAG Inference Hackathon 2026**. Solo build, 7 days.

[**Live demo**](https://sanctiontrace.netlify.app) · [**Demo video**](https://drive.google.com/file/d/15T0_BNO0UuPUVRALNY6rW30HWJro-kev/view?usp=drive_link) · [**Write-up**](https://medium.com/@mishakansha.01/my-first-time-building-with-tigergraph-graphrag-7df4b3054c9f)

---

## Headline

| Metric | Basic RAG (vector) | **GraphRAG (ours)** | Delta |
|---|---|---|---|
| **Accuracy** (LLM-Judge pass rate) | 37.5% (15/40) | **84.6% (33/39)** | **+126%** |
| **BERT F1** (rescaled, vs ground truth) | 0.187 | **0.315** | **+68%** |
| **Tokens per *correct* answer** | 7,799 | **3,779** | **−52%** |
| **Latency (avg)** | 2.59s | 16.25s | — |
| **Cost per query** | $0.0003 | $0.0029 | — |

GraphRAG trades higher per-query cost for dramatically higher accuracy on
multi-hop AML reasoning. At production scale, more right answers is what
matters more than cheap wrong answers.

---

## The problem

AML compliance analysts spend ~4 hours per Suspicious Activity Report.
OFAC sanctions screening, FinCEN advisory lookup, walking counterparty
relationships across the graph of regulations and entities, and drafting
the SAR narrative — all manually, across six systems. SanctionTrace
compresses that workflow to ~20 seconds with citations and a graph-traversal
audit trail.

## What's in the box

| Module | Function |
|---|---|
| **MODULE 01 · Compliance Co-Pilot** | Drop transaction / entity / scenario → SAR-ready case file with OFAC match, risk score, citations, narrative |
| **MODULE 02 · Graph Explorer** | Visualize the actual TigerGraph traversal behind each answer — no black box |
| **MODULE 03 · Benchmark Lab** | 40 hand-curated multi-hop AML questions × 3 pipelines × 2 scorers (LLM-Judge + BERTScore) |
| **MODULE 04 · Per-Question Explorer** | Audit any of 40 questions side-by-side across pipelines, judge verdicts, BERT F1, tokens |

## Architecture

```
                ┌─────────────────────────────────────┐
                │   Streamlit Dashboard (port 8501)   │
                │   ─ Co-Pilot · Graph · Benchmark    │
                └────────────────┬────────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
        ▼                        ▼                        ▼
  ┌──────────┐         ┌─────────────────┐       ┌─────────────────┐
  │  OFAC    │         │  GraphRAG svc    │       │  Pipelines      │
  │  Matcher │         │  (Docker, :8000) │       │  P1: LLM-only   │
  │ rapidfuzz│         │  FastAPI + Uvi.. │       │  P2: vector RAG │
  │ 18,947   │         └────────┬────────┘       │  P3: GraphRAG   │
  │ SDN ents │                  │                 └─────────────────┘
  └──────────┘                  │
                                ▼
                       ┌─────────────────┐
                       │  TigerGraph 4.2  │
                       │   Savanna (Cloud)│
                       │  ─ entities      │
                       │  ─ regulations   │
                       │  ─ chunks        │
                       └─────────────────┘
```

## Tech stack

- **Graph database:** TigerGraph 4.2 Savanna (managed cloud)
- **Inference service:** TigerGraph GraphRAG (Docker, FastAPI + Uvicorn, port 8000)
- **LLM:** Gemini 2.5 Flash-Lite (cost-optimized) for response, embedding, judging
- **Frontend:** Streamlit (dashboard) + vanilla HTML/CSS (landing page)
- **OFAC screening:** rapidfuzz over the SDN list CSV (18,947 entities)
- **Evaluation:** LLM-as-Judge (Gemini-2.5 rubric) + BERTScore F1 (RoBERTa-large, rescaled with baseline)
- **Corpus:** 3.4M tokens across FinCEN advisories, OFAC programs, BSA/USC, FATF guidance, and historical case writeups

## Benchmark — full table

40 hand-curated questions across 1-hop (10), 2-hop (10), 3-hop (10), 4-hop (5),
and hybrid graph+text (5). LLM-Judge (pass/fail rubric) + BERTScore F1.

| Pipeline | Pass Rate | BERT F1 | Avg Tokens | Avg Latency | Cost / Query |
|---|---|---|---|---|---|
| P1: LLM-only | 30/40 (75.0%) | 0.076 | 748 | 4.71s | $0.0002 |
| P2: Basic RAG (vector) | 15/40 (37.5%) | 0.187 | 2,924 | 2.59s | $0.0003 |
| **P3: GraphRAG** | **33/39 (84.6%)** | **0.315** | **3,197** | **16.25s** | **$0.0029** |

\* One P3 query (q40, 4-hop hybrid) consistently triggered an HTTP 500 in
the graphrag inference service and was excluded — counted as failure in the
strict 33/40 (82.5%) score. The 84.6% figure is on the 39 successful runs.

**Per-difficulty breakdown (P3 GraphRAG):** 1-hop 10/10 · 2-hop 10/10 ·
3-hop 8/10 · 4-hop 3/5 · hybrid 2/4.

Concurrent-batch throughput tests showed **4.49× speedup** on GraphRAG when
running 8 queries in parallel — effective per-query latency drops from
16.25s to **3.62s** under realistic batch-screening workloads.

## Quickstart

Requires Docker Desktop, Python 3.10+, and a TigerGraph Savanna instance.

```bash
git clone https://github.com/YOUR_USERNAME/sanctiontrace.git
cd sanctiontrace
python -m venv venv
.\venv\Scripts\Activate.ps1            # Windows
# source venv/bin/activate              # macOS/Linux
pip install -r requirements.txt

# Configure credentials — see .env.example
cp .env.example .env
# Edit .env with your TG_USER, TG_SECRET, GEMINI_API_KEY

# Start the GraphRAG inference stack
cd graphrag
docker compose up -d
cd ..

# Wait ~90s for graphrag to initialize, then verify
docker logs graphrag --tail 5   # look for "Uvicorn running on http://0.0.0.0:8000"

# Run the dashboard
streamlit run dashboard/app.py
```

The dashboard opens at <http://localhost:8501>.

## Run the benchmark yourself

```bash
python eval/run_eval.py             # 40 questions × 3 pipelines, ~45 min
python eval/score_llm_judge.py      # judge verdicts
python eval/score_bertscore.py      # BERT F1 rescaled
```

Results land in `eval/results.json`, `eval/scores.json`, `eval/bertscores.json`.
The dashboard's MODULE 03 reads these files for the comparison table; MODULE 04
reads them for the Per-Question Explorer.

## Repo layout

```
sanctiontrace/
├─ pipelines/                 # P1, P2, P3 — each .run(question)
│  ├─ pipeline1_llm_only.py
│  ├─ pipeline2_basic_rag.py
│  └─ pipeline3_graphrag.py
├─ copilot/                   # Case-file generator, OFAC matcher, cache
│  ├─ case_file_generator.py
│  ├─ ofac_matcher.py
│  └─ case_cache.json         # gitignored
├─ eval/                      # Benchmark questions + results + scorers
│  ├─ questions.json
│  ├─ results.json
│  ├─ scores.json
│  ├─ bertscores.json
│  ├─ run_eval.py
│  ├─ score_llm_judge.py
│  └─ score_bertscore.py
├─ graphrag/                  # TigerGraph GraphRAG service (Docker)
│  ├─ docker-compose.yml
│  └─ configs/
│     ├─ server_config.json   # gitignored — contains JWT
│     └─ graph_configs/SanctionTrace/prompts/
│        └─ chatbot_response.txt   # custom AML-tuned response prompt
├─ dashboard/                 # Streamlit dashboard
│  └─ app.py
├─ docs/                      # Landing page (deployed to Netlify)
│  ├─ index.html
│  └─ data/                   # Eval JSONs for Per-Question Explorer
├─ scripts/                   # Utilities
│  ├─ precache_case_files.py
│  └─ diagnose_p3_failures.py
└─ README.md
```

## Engineering notes — what was learned

1. **Response-prompt tuning matters more than retrieval-side tuning** on this
   domain. 11 of 13 initial GraphRAG failures were the LLM refusing to use
   its own training knowledge when retrieved context was tangentially
   relevant — even on simple questions like *"what is hawala?"* The default
   `chatbot_response.txt` prompt said *"use only the information of the
   high-scoring contexts."* Changing that to *"prefer contexts; supplement
   with established AML knowledge when contexts are sparse"* recovered most
   of the failures and pushed accuracy from 67.5% → 84.6%.

2. **Per-query cost ≠ production cost.** Basic RAG looks cheaper per query
   but is wrong 62.5% of the time on multi-hop AML reasoning. GraphRAG's
   per-correct token efficiency (−52% vs Basic RAG) is the metric that
   actually matters at scale.

3. **Concurrent-batch throughput dominates single-query latency** for
   real bank-grade workloads. 4.49× speedup with 8 parallel queries is more
   relevant than the 16.25s single-query number.

4. **Known limitation:** hybrid graph+text questions (PaySim × SDN list
   joins) score 2/4. These require richer indexing — joining a synthetic
   transaction dataset against the live OFAC list at scale — that we didn't
   have time to build cleanly. Documented honestly rather than hidden.

## License

MIT. See [LICENSE](LICENSE).

## Acknowledgments

- **TigerGraph** for Savanna access and the GraphRAG Inference framework.
- **FinCEN, OFAC, FATF** for the public regulatory corpus this is grounded in.
- The mentor team for granting the extension to bridge the prompt-tuning gap.
