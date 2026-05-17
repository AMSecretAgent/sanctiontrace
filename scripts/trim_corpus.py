"""Trim Treasury releases to most recent ~550 (keeps ~2.5M total tokens)."""

from pathlib import Path

TREASURY_DIR = Path("data/raw/text_corpus/treasury_releases")
KEEP_MOST_RECENT = 550

files = sorted(TREASURY_DIR.glob("*.txt"),
               key=lambda p: int(p.stem.replace("jy", "")))
to_delete = files[:-KEEP_MOST_RECENT] if len(files) > KEEP_MOST_RECENT else []

print(f"Total files:    {len(files)}")
print(f"Keeping (most recent): {min(KEEP_MOST_RECENT, len(files))}")
print(f"Deleting (older):      {len(to_delete)}")

for f in to_delete:
    f.unlink()

print("Done.")