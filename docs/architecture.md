# SanctionTrace — System Architecture

## Query Flow (3 pipelines compared)

```mermaid
flowchart TB
    Q[/"User question<br/>e.g., 'What are FinCEN warning signs of TBML?'"/]

    Q --> P1["<b>P1: LLM-only</b>"]
    Q --> P2["<b>P2: Basic RAG</b>"]
    Q --> P3["<b>P3: GraphRAG</b>"]

    P1 --> G1["Gemini 2.5 Flash-Lite"]
    G1 --> A1["Answer<br/>~748 tokens<br/>75% accuracy*"]

    P2 --> E2["Embed query<br/>(all-MiniLM-L6-v2)"]
    E2 --> C2[("ChromaDB<br/>top-5 chunks")]
    C2 --> S2["Stuff prompt"]
    S2 --> G2["Gemini 2.5 Flash-Lite"]
    G2 --> A2["Answer<br/>~2,924 tokens<br/>37.5% accuracy"]

    P3 --> GR["graphrag service<br/>localhost:8000"]
    GR --> E3["Embed query<br/>(gemini-embedding-001)"]
    E3 --> TG[("TigerGraph Savanna<br/>SanctionTrace graph")]
    TG --> H3["Hybrid retrieval:<br/>chunks + entities + communities"]
    H3 --> C3["Generate 2 candidate<br/>answers"]
    C3 --> R3["LLM rerank"]
    R3 --> F3["Final generation"]
    F3 --> A3["Answer<br/>~2,144 tokens<br/>67.5% accuracy"]

    style A1 fill:#e8f5e9
    style A2 fill:#ffebee
    style A3 fill:#e3f2fd
    style P3 fill:#1976d2,color:#fff
    style GR fill:#1976d2,color:#fff
    style TG fill:#1976d2,color:#fff
```

*P1's 75% comes from Gemini's pre-trained knowledge of public topics — it has no access to the corpus. On a private corpus (the real-world AML scenario), P1 would collapse.

## Ingestion Pipeline (one-time setup)

```mermaid
flowchart LR
    DOCS[/"644 source documents<br/>PDFs · MD · TXT · HTML"/]
    DOCS --> CONVERT["convert_corpus_to_json.py<br/>extract text"]
    CONVERT --> JSON[/"644 JSON files<br/>~3.4M tokens total"/]
    JSON --> UPLOAD["docker cp to<br/>/code/uploads"]
    UPLOAD --> INGEST["graphrag /ingest<br/>Document + Content vertices"]
    INGEST --> ECC["graphrag-ecc<br/>Entity Concept Cluster"]
    ECC --> EMB["Embeddings<br/>(gemini-embedding-001)"]
    ECC --> ENT["Entity extraction<br/>(Gemini 2.5 Flash)"]
    ECC --> COMM["Community detection"]
    EMB --> GRAPH[("Final graph:<br/>7 vertex types<br/>13 edge types<br/>vector indexes")]
    ENT --> GRAPH
    COMM --> GRAPH

    style GRAPH fill:#1976d2,color:#fff
```

## Component Stack

| Layer | Component | Purpose |
|---|---|---|
| **Graph database** | TigerGraph 4.2 (Savanna, TG-00 tier) | Stores graph: Documents, Chunks, Entities, Communities, plus embeddings on each |
| **GraphRAG runtime** | tigergraph/graphrag Docker stack (5 services) | Hybrid retrieval, candidate generation, scoring, response generation |
| **Vector store** | ChromaDB | Top-K chunk retrieval for Basic RAG baseline |
| **LLM** | Gemini 2.5 Flash-Lite | All 3 pipelines for fair comparison |
| **Embedding model** | gemini-embedding-001 (graph), all-MiniLM-L6-v2 (Chroma) | 1536-dim and 384-dim respectively |
| **Eval scoring** | Gemini Flash-Lite (LLM-judge), roberta-large via bert_score | PASS/FAIL verdicts + BERTScore F1 rescaled |

## Graph Schema (TigerGraph)

**7 vertex types**: `Document`, `DocumentChunk`, `Entity`, `Community`, `Content`, `RelationshipType`, `EntityType`

**13 edge types** (plus reverses): `HAS_CONTENT`, `CONTAINS_ENTITY`, `MENTIONS_RELATIONSHIP`, `IS_HEAD_OF`, `HAS_TAIL`, `IS_AFTER`, `HAS_CHILD`, `ENTITY_HAS_TYPE`, `RELATIONSHIP_TYPE`, `RELATIONSHIP`, `IN_COMMUNITY`, `LINKS_TO`, `HAS_PARENT`

Vector indexes: on `Document` and `DocumentChunk` for fast hybrid search.