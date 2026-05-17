"""Count total tokens in the SanctionTrace text corpus."""

from pathlib import Path

import tiktoken
from pypdf import PdfReader

CORPUS_DIR    = Path("data/raw/text_corpus")
TARGET_TOKENS = 2_200_000

encoder = tiktoken.get_encoding("cl100k_base")


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            reader = PdfReader(str(path))
            return "\n".join(p.extract_text() or "" for p in reader.pages)
        except Exception as e:
            print(f"  ! PDF error {path.name}: {e}")
            return ""
    if suffix in {".txt", ".md"}:
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            print(f"  ! Text error {path.name}: {e}")
            return ""
    return ""


def main():
    if not CORPUS_DIR.exists():
        print(f"Corpus dir not found: {CORPUS_DIR}")
        return

    files = [p for p in CORPUS_DIR.rglob("*") if p.is_file()]
    print(f"Scanning {len(files)} files in {CORPUS_DIR}...\n")

    total_tokens = 0
    counted      = 0
    breakdown    = []

    for path in files:
        text = extract_text(path)
        if not text:
            continue
        n_tokens = len(encoder.encode(text))
        total_tokens += n_tokens
        counted += 1
        breakdown.append((str(path.relative_to(CORPUS_DIR)), n_tokens))

    breakdown.sort(key=lambda x: -x[1])

    print("=== Top 15 files by tokens ===")
    for rel, n in breakdown[:15]:
        print(f"  {n:>10,}  {rel}")

    print("\n=== Corpus Token Report ===")
    print(f"Files counted:  {counted}")
    print(f"Total tokens:   {total_tokens:,}")
    print(f"Target:         {TARGET_TOKENS:,}")
    if total_tokens >= TARGET_TOKENS:
        print(f"Status:         PASS  (over by {total_tokens - TARGET_TOKENS:,})")
    else:
        short = TARGET_TOKENS - total_tokens
        print(f"Status:         SHORT by {short:,} ({short / TARGET_TOKENS * 100:.0f}% gap)")


if __name__ == "__main__":
    main()