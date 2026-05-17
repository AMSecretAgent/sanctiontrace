"""Bulk-download Treasury press releases (HTML), extract text. Aims for ~500K-1M tokens."""

import re
import time
from pathlib import Path
import requests

OUT_DIR = Path("data/raw/text_corpus/treasury_releases")
OUT_DIR.mkdir(parents=True, exist_ok=True)
USER_AGENT = "SanctionTrace-Hackathon/1.0 (educational research)"
BASE = "https://home.treasury.gov/news/press-releases/"

# Try jy0001 - jy3000 (covers ~2021-2024 Treasury press releases).
# Many will 404 but lots will hit sanctions/AML/enforcement content.
START, END = 1, 3000


def strip_html(html: str) -> str:
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*>.*?</style>', '',  html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', html)
    for entity, replacement in [('&nbsp;', ' '), ('&amp;', '&'), ('&lt;', '<'),
                                ('&gt;', '>'), ('&quot;', '"'),
                                ('&#x27;', "'"), ('&#39;', "'"), ('&ldquo;', '"'),
                                ('&rdquo;', '"'), ('&rsquo;', "'"), ('&lsquo;', "'"),
                                ('&mdash;', '—'), ('&ndash;', '–')]:
        text = text.replace(entity, replacement)
    return re.sub(r'\s+', ' ', text).strip()


def main():
    print(f"Scanning jy{START:04d} to jy{END:04d}\n")
    ok = skip = fail = empty = 0

    for n in range(START, END + 1):
        slug = f"jy{n:04d}"
        out_path = OUT_DIR / f"{slug}.txt"

        if out_path.exists() and out_path.stat().st_size > 500:
            skip += 1
            continue

        try:
            r = requests.get(BASE + slug,
                             headers={"User-Agent": USER_AGENT},
                             timeout=30, allow_redirects=True)
            if r.status_code == 404:
                fail += 1
                continue
            r.raise_for_status()
            text = strip_html(r.text)
            if len(text) > 1000:
                out_path.write_text(text, encoding="utf-8")
                ok += 1
                if ok % 25 == 0:
                    print(f"  ...{ok} downloaded, scanning {slug}")
            else:
                empty += 1
        except Exception:
            fail += 1

        time.sleep(0.3)

    print(f"\n=== Summary ===")
    print(f"Downloaded:    {ok}")
    print(f"Already had:   {skip}")
    print(f"Empty/short:   {empty}")
    print(f"404/fail:      {fail}")


if __name__ == "__main__":
    main()