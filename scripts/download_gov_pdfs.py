"""Bulk-download FinCEN + Treasury PDFs for corpus expansion."""

import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

OUT_DIR = Path("data/raw/text_corpus/gov_pdfs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
USER_AGENT = "SanctionTrace-Hackathon/1.0 (educational research)"

URLS = [
    # === FinCEN Financial Trend Analyses (large reports) ===
    "https://www.fincen.gov/system/files/shared/Financial_Trend_Analysis_BEC_FINAL.pdf",
    "https://www.fincen.gov/system/files/2021-10/Financial%20Trend%20Analysis_Ransomware%20508%20FINAL.pdf",
    "https://www.fincen.gov/sites/default/files/shared/FTA_Human_Trafficking_FINAL508.pdf",
    "https://www.fincen.gov/sites/default/files/2022-11/Financial%20Trend%20Analysis_Ransomware%20FTA%202_508%20FINAL.pdf",
    "https://www.fincen.gov/system/files/2022-12/Financial%20Trend%20Analysis_Russian%20Oligarchs%20FTA%20_Final.pdf",
    "https://www.fincen.gov/system/files/2025-10/FTA-Iranian-Shadow-Banking.pdf",
    "https://www.fincen.gov/system/files/shared/FTA_Elder_Financial_Exploitation_508Final.pdf",
    "https://www.fincen.gov/system/files/2025-09/Crossborderguidance-508C.pdf",

    # === FinCEN Advisories ===
    "https://www.fincen.gov/sites/default/files/advisory/2019-05-10/FinCEN%20Advisory%20CVC%20FINAL%20508.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2020-10-15/Advisory%20Human%20Trafficking%20508%20FINAL_0.pdf",
    "https://www.fincen.gov/sites/default/files/shared/FinCEN%20OCSE%20Notice%20508C.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2024-05-07/FinCEN-Advisory-Iran-Backed-TF-508C.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2021-11-08/FinCEN%20Ransomware%20Advisory_FINAL_508_.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2020-07-14/FATF_June_2020_Advisory_FINAL_508.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2020-10-01/Advisory%20Ransomware%20FINAL%20508.pdf",
    "https://www.fincen.gov/sites/default/files/advisory/2020-10-13/Advisory%20Unemployment%20Insurance%20COVID%2019%20508%20Final.pdf",
    "https://www.fincen.gov/system/files/advisory/2022-04-14/FinCEN%20Advisory%20Corruption%20FINAL%20508.pdf",
    "https://www.fincen.gov/system/files/advisory/2025-04-01/FinCEN-Advisory-ISIS-508C.pdf",

    # === Treasury National Risk Assessments (huge, 100+ pages each) ===
    "https://home.treasury.gov/system/files/136/2024-National-Terrorist-Financing-Risk-Assessment.pdf",
    "https://home.treasury.gov/system/files/136/2024-National-Money-Laundering-Risk-Assessment.pdf",
    "https://home.treasury.gov/system/files/136/2024-National-Proliferation-Financing-Risk-Assessment.pdf",
    "https://home.treasury.gov/system/files/136/2024-National-Strategy-for-Combatting-Terrorist-and-Other-Illicit-Financing.pdf",
]


def download(url: str):
    filename = unquote(Path(urlparse(url).path).name)
    out_path = OUT_DIR / filename
    if out_path.exists() and out_path.stat().st_size > 1000:
        return "SKIP", filename, out_path.stat().st_size
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        r.raise_for_status()
        out_path.write_bytes(r.content)
        return "OK", filename, len(r.content)
    except Exception as e:
        return "FAIL", filename, f"{type(e).__name__}: {e}"


def main():
    print(f"Downloading {len(URLS)} PDFs to {OUT_DIR}\n")
    ok = skip = fail = 0
    total_bytes = 0

    for url in URLS:
        status, name, info = download(url)
        if status == "OK":
            ok += 1
            total_bytes += info
            print(f"OK    {name}  ({info / 1024:.1f} KB)")
        elif status == "SKIP":
            skip += 1
            total_bytes += info
            print(f"SKIP  {name}")
        else:
            fail += 1
            print(f"FAIL  {name}: {info}")
        time.sleep(0.5)

    print(f"\n=== Summary ===")
    print(f"Downloaded:    {ok}")
    print(f"Already had:   {skip}")
    print(f"Failed:        {fail}")
    print(f"Total size:    {total_bytes / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()