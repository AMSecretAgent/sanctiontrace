import shutil
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent

REPLACEMENTS = [
    ("README.md", [
        ("67.5%", "84.6%"), ("27/40", "33/39"),
        ("18.70s", "16.25s"), ("18.7s", "16.25s"),
        ("1,783 tokens", "3,197 tokens"), ("1,783", "3,197"),
        ("$0.0014", "$0.0029"), ("0.306", "0.315"),
        ("+80% accuracy", "+126% accuracy"),
        ("−66% tokens", "−52% tokens / correct"),
        ("-66% tokens", "-52% tokens / correct"),
        ("−62% cost", "+68% BERT F1"),
        ("-62% cost", "+68% BERT F1"),
    ]),
    ("docs/index.html", [
        ("67.5%", "84.6%"), ("27/40", "33/39"),
        ("+80%", "+126%"), ("−66%", "−52%"), ("-66%", "-52%"),
        ("−62%", "+68%"), ("-62%", "+68%"),
        ("18.70s", "16.25s"), ("18.7s", "16.25s"),
        ("1,783", "3,197"), ("0.306", "0.315"),
        ("COST / CORRECT", "BERT F1 vs P2"),
    ]),
    ("dashboard/app.py", [
        ("67.5%", "84.6%"), ("27/40", "33/39"),
        ("18.70s", "16.25s"), ("18.7s", "16.25s"),
        ("avg case 18.7s", "avg case 16.25s"),
        ("1,783", "3,197"), ("$0.0014", "$0.0029"), ("0.306", "0.315"),
        ("+80% accuracy", "+126% accuracy"),
        ("−66% tok/correct", "−52% tok/correct"),
        ("−62% cost/correct", "+68% BERT F1"),
    ]),
    ("BLOG.md", [
        ("67.5%", "84.6%"), ("27/40", "33/39"),
        ("18.70s", "16.25s"), ("18.7s", "16.25s"),
        ("1,783", "3,197"), ("$0.0014", "$0.0029"), ("0.306", "0.315"),
        ("+80% accuracy", "+126% accuracy"),
        ("−66% tokens / correct", "−52% tokens / correct"),
        ("−62% cost / correct", "+68% BERT F1"),
    ]),
]

print("=" * 70)
print("  Locking final numbers across submission docs")
print("=" * 70)

total = 0
for fname, repls in REPLACEMENTS:
    p = PROJ_ROOT / fname
    if not p.exists():
        print(f"[skip] {fname} not found")
        continue
    text = p.read_text(encoding="utf-8")
    fc = 0
    for old, new in repls:
        if old in text:
            n = text.count(old)
            text = text.replace(old, new)
            fc += n
            print(f"  {fname}: '{old}' -> '{new}' ({n})")
    if fc > 0:
        p.write_text(text, encoding="utf-8")
        print(f"  --> {fname}: {fc} changes\n")
    total += fc

print(f"\nTotal: {total} replacements\n")

print("Copying eval JSONs into docs/data/ for the Per-Question Explorer...")
dd = PROJ_ROOT / "docs" / "data"
dd.mkdir(parents=True, exist_ok=True)
for f in ("results.json", "scores.json", "bertscores.json", "questions.json"):
    src = PROJ_ROOT / "eval" / f
    if src.exists():
        shutil.copy2(src, dd / f)
        print(f"  copied eval/{f}")

print("\nDONE.")
