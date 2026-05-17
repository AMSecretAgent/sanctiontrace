"""
Convert the SanctionTrace corpus (PDFs, TXT, MD, HTML) into the JSON format
that TigerGraph GraphRAG's load_documents_content_json_with_images job expects.

Output: one JSON file per source document, written to data/processed/graphrag_json/

Each output JSON has the shape:
{
    "doc_id":   "<safe id derived from relative file path>",
    "doc_type": "<file extension without leading dot>",
    "content":  "<extracted plain text>"
}
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# ---- Ensure pypdf is installed -----------------------------------------------
try:
    from pypdf import PdfReader  # type: ignore
except ImportError:
    print("pypdf not installed; installing now...", flush=True)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "pypdf"])
    from pypdf import PdfReader  # type: ignore

# ---- Paths -------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent  # project root
CORPUS_DIR = ROOT / "data" / "raw" / "text_corpus"
OUTPUT_DIR = ROOT / "data" / "processed" / "graphrag_json"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MIN_CONTENT_CHARS = 200  # skip near-empty docs

# ---- Helpers -----------------------------------------------------------------
def safe_id(rel_path: Path) -> str:
    """Make a TigerGraph-safe doc_id from a relative file path."""
    # e.g. "wikipedia/Money_Laundering.txt" -> "wikipedia_money_laundering"
    s = str(rel_path.with_suffix(""))
    s = s.replace("/", "_").replace("\\", "_")
    s = re.sub(r"[^a-zA-Z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_").lower()
    return s

def extract_pdf(filepath: Path) -> str:
    try:
        reader = PdfReader(str(filepath))
        parts = []
        for page in reader.pages:
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                continue
        return "\n".join(parts).strip()
    except Exception as e:
        print(f"  ! PDF error on {filepath.name}: {e}", flush=True)
        return ""

def extract_text(filepath: Path) -> str:
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except Exception as e:
        print(f"  ! Text error on {filepath.name}: {e}", flush=True)
        return ""

# ---- Main loop ---------------------------------------------------------------
def main() -> None:
    print(f"Source corpus: {CORPUS_DIR}")
    print(f"Output:        {OUTPUT_DIR}\n")

    converted, skipped, total_chars = 0, 0, 0
    seen_ids: set[str] = set()

    SUPPORTED = {".pdf", ".txt", ".md", ".html", ".htm"}

    files = sorted(p for p in CORPUS_DIR.rglob("*") if p.is_file())
    print(f"Found {len(files)} candidate files in corpus dir.\n")

    for fp in files:
        suffix = fp.suffix.lower()
        if suffix not in SUPPORTED:
            continue

        rel = fp.relative_to(CORPUS_DIR)
        if suffix == ".pdf":
            content = extract_pdf(fp)
        else:
            content = extract_text(fp)

        if len(content) < MIN_CONTENT_CHARS:
            skipped += 1
            continue

        doc_id = safe_id(rel)
        if doc_id in seen_ids:
            doc_id = f"{doc_id}_{converted}"  # de-duplicate
        seen_ids.add(doc_id)

        doc = {
            "doc_id":   doc_id,
            "doc_type": suffix[1:],
            "content":  content,
        }

        out = OUTPUT_DIR / f"{doc_id}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

        converted += 1
        total_chars += len(content)

        if converted % 25 == 0:
            print(f"  ... {converted} done; total chars so far: {total_chars:,}", flush=True)

    print(f"\nDONE. Converted {converted} docs, skipped {skipped} (under {MIN_CONTENT_CHARS} chars).")
    print(f"Total chars: {total_chars:,}  (~{total_chars // 4:,} tokens)")
    print(f"Output dir:  {OUTPUT_DIR}")

if __name__ == "__main__":
    main()