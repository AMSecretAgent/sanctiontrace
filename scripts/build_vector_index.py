"""
Build the ChromaDB vector index for Pipeline 2 (Basic RAG).
Reads corpus -> 512-token chunks (50 overlap) -> all-MiniLM-L6-v2 embeddings -> ChromaDB.
"""

import time
from pathlib import Path

import chromadb
import tiktoken
from chromadb.utils import embedding_functions
from pypdf import PdfReader

CORPUS_DIR      = Path("data/raw/text_corpus")
DB_DIR          = Path("data/processed/chromadb")
DB_DIR.mkdir(parents=True, exist_ok=True)

COLLECTION_NAME = "sanctiontrace"
CHUNK_SIZE      = 512
CHUNK_OVERLAP   = 50
EMBED_MODEL     = "all-MiniLM-L6-v2"
BATCH_SIZE      = 100

encoder = tiktoken.get_encoding("cl100k_base")


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            reader = PdfReader(str(path))
            return "\n".join(p.extract_text() or "" for p in reader.pages)
        except Exception:
            return ""
    if suffix in {".txt", ".md"}:
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return ""
    return ""


def chunk_text(text: str):
    tokens = encoder.encode(text)
    step = CHUNK_SIZE - CHUNK_OVERLAP
    chunks = []
    for i in range(0, len(tokens), step):
        piece = tokens[i:i + CHUNK_SIZE]
        if not piece:
            break
        chunks.append(encoder.decode(piece))
        if i + CHUNK_SIZE >= len(tokens):
            break
    return chunks


def main():
    print(f"Building ChromaDB at {DB_DIR}\n")

    client = chromadb.PersistentClient(path=str(DB_DIR))
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBED_MODEL
    )

    # Fresh start
    try:
        client.delete_collection(COLLECTION_NAME)
        print(f"Deleted existing collection '{COLLECTION_NAME}'")
    except Exception:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    files = [p for p in CORPUS_DIR.rglob("*") if p.is_file()]
    print(f"Found {len(files)} files. Chunking...")

    all_chunks, all_metas, all_ids = [], [], []
    extraction_fails = 0

    for path in files:
        text = extract_text(path)
        if not text or len(text) < 100:
            extraction_fails += 1
            continue
        rel = str(path.relative_to(CORPUS_DIR))
        for idx, chunk in enumerate(chunk_text(text)):
            all_chunks.append(chunk)
            all_metas.append({"source": rel, "chunk_index": idx})
            all_ids.append(f"{rel}::chunk_{idx}")

    print(f"Files used:      {len(files) - extraction_fails}")
    print(f"Files skipped:   {extraction_fails} (empty or extraction failed)")
    print(f"Total chunks:    {len(all_chunks)}")
    print(f"\nEmbedding + storing in batches of {BATCH_SIZE}...")

    start = time.time()
    for i in range(0, len(all_chunks), BATCH_SIZE):
        end = min(i + BATCH_SIZE, len(all_chunks))
        collection.add(
            documents=all_chunks[i:end],
            metadatas=all_metas[i:end],
            ids=all_ids[i:end],
        )
        if (end // BATCH_SIZE) % 5 == 0 or end == len(all_chunks):
            elapsed = time.time() - start
            pct = end / len(all_chunks)
            eta = elapsed / pct - elapsed if pct > 0 else 0
            print(f"  {end:5d}/{len(all_chunks):5d}  "
                  f"({pct*100:5.1f}%)  elapsed {elapsed:6.0f}s  ETA {eta:5.0f}s")

    print(f"\nDone. Collection '{COLLECTION_NAME}' has {collection.count()} chunks.")


if __name__ == "__main__":
    main()