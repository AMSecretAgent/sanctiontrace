"""
Expand the SanctionTrace text corpus to >=2.2M tokens.

BATCHED Wikipedia API approach — requests up to 50 articles per HTTP call,
which reduces ~220 requests down to ~5 batched calls. Practically eliminates
rate-limit failures.

Output: data/raw/text_corpus/wikipedia/<title>.txt
"""

import re
import time
from pathlib import Path

import requests

OUT_DIR    = Path("data/raw/text_corpus/wikipedia")
OUT_DIR.mkdir(parents=True, exist_ok=True)

WIKI_API   = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "SanctionTrace-Hackathon/1.0 (educational research)"
BATCH_SIZE = 20  # Wikipedia's API max for non-bot clients

ARTICLES = [
    # === Core regulatory & institutional ===
    "Money laundering", "Anti-money laundering", "Financial Action Task Force",
    "Office of Foreign Assets Control", "Financial Crimes Enforcement Network",
    "Bank Secrecy Act", "Patriot Act", "Suspicious activity report",
    "Currency transaction report",
    "Specially Designated Nationals and Blocked Persons List",
    "Know your customer", "Customer due diligence", "Beneficial ownership",
    "Politically exposed person", "Egmont Group of Financial Intelligence Units",
    "Wolfsberg Group", "Basel Committee on Banking Supervision",
    "Foreign Account Tax Compliance Act", "Common Reporting Standard",
    "United Nations Convention against Corruption",

    # === Sanctions ===
    "International sanctions", "United States sanctions", "European Union sanctions",
    "United Nations Security Council resolutions", "Sanctions against Iran",
    "Sanctions against North Korea",
    "International sanctions during the Russo-Ukrainian War",
    "United States embargo against Cuba",
    "International sanctions against Venezuela",
    "Magnitsky Act",

    # === Laws & acts ===
    "Foreign Corrupt Practices Act", "Bribery Act 2010",
    "Securities Act of 1933", "Securities Exchange Act of 1934",
    "Dodd–Frank Wall Street Reform and Consumer Protection Act",
    "Sarbanes–Oxley Act", "Glass–Steagall legislation",

    # === Methodologies ===
    "Smurfing", "Structuring", "Trade-based money laundering", "Hawala",
    "Shell corporation", "Offshore financial centre", "Tax haven",
    "Bearer share", "Round-tripping (finance)", "Money mule",
    "Black market", "Underground banking", "Informal value transfer system",

    # === Major scandals & cases ===
    "Panama Papers", "Paradise Papers", "Pandora Papers", "FinCEN Files",
    "1Malaysia Development Berhad scandal", "1Malaysia Development Berhad",
    "Bernie Madoff", "Madoff investment scandal", "Enron scandal", "Enron",
    "WorldCom", "Danske Bank money laundering scandal", "Wirecard scandal",
    "Wirecard", "FTX (company)", "Sam Bankman-Fried",
    "Bank of Credit and Commerce International", "LuxLeaks",
    "Operation Car Wash", "Petrobras",
    "Wells Fargo account fraud scandal", "Volkswagen emissions scandal",
    "Theranos", "Elizabeth Holmes", "Arthur Andersen",
    "Banco Espírito Santo", "Toshiba accounting scandal",
    "Financial crisis of 2007–2008", "Subprime mortgage crisis",
    "FIFA corruption case", "Lockheed bribery scandals",
    "Siemens AG", "Halliburton", "Allen Stanford",

    # === Banks ===
    "HSBC", "Wachovia", "Standard Chartered", "Deutsche Bank",
    "Credit Suisse", "BNP Paribas", "Goldman Sachs", "JPMorgan Chase",
    "Citigroup", "Lehman Brothers", "Bear Stearns", "Bank of America",
    "Vatican Bank", "Bank for International Settlements",
    "World Bank", "International Monetary Fund",
    "European Central Bank", "Federal Reserve", "Banking in Switzerland",

    # === Cartels & organized crime ===
    "Joaquín Guzmán", "Pablo Escobar", "Medellín Cartel", "Sinaloa Cartel",
    "Cartel", "Drug cartel", "Russian mafia", "Sicilian Mafia",
    "American Mafia", "Yakuza", "Triad (organized crime)", "Organized crime",
    "Genovese crime family", "Gambino crime family",
    "Al Capone", "Lucky Luciano", "John Gotti", "Whitey Bulger",
    "Meyer Lansky", "Frank Lucas (American gangster)",
    "Mexican drug war", "Colombian conflict",

    # === Drugs ===
    "Drug trafficking", "Illegal drug trade", "War on drugs",
    "Cocaine", "Heroin", "Methamphetamine", "Fentanyl", "Narcoterrorism",

    # === Crypto & crime ===
    "Cryptocurrency and crime", "Bitcoin", "Ethereum",
    "Cryptocurrency tumbler", "Monero", "Zcash", "Mt. Gox",
    "Silk Road (marketplace)", "Tornado Cash", "Ross Ulbricht",
    "Bitfinex", "Binance", "Privacy coin", "Stablecoin",
    "Tether (cryptocurrency)",

    # === Terrorism financing ===
    "Terrorism financing", "Hezbollah", "Hamas", "Charity fraud",
    "Al-Qaeda", "Islamic State",

    # === Investigations & enforcement ===
    "International Consortium of Investigative Journalists",
    "Forensic accounting", "Asset recovery", "Asset forfeiture",
    "Civil forfeiture in the United States",
    "Mutual legal assistance treaty", "Extradition", "Whistleblower",
    "Sergei Magnitsky", "William Browder",
    "Federal Bureau of Investigation", "Drug Enforcement Administration",
    "Securities and Exchange Commission",
    "Interpol", "Europol",

    # === Key people ===
    "Charles Ponzi", "Jordan Belfort", "Marc Rich",
    "Raj Rajaratnam", "Jho Low", "Najib Razak",

    # === Crime types ===
    "Wire fraud", "Mail fraud", "Securities fraud", "Bank fraud",
    "Insider trading", "Market manipulation", "Ponzi scheme",
    "Pyramid scheme", "Insurance fraud", "Tax evasion", "Tax avoidance",
    "Embezzlement", "Bribery", "Corruption", "Kickback (bribery)",
    "White-collar crime", "Financial crime", "Identity theft",
    "Phishing", "Cybercrime", "Ransomware", "Fraud",

    # === Tax havens ===
    "Cayman Islands", "British Virgin Islands", "Switzerland",
    "Bahamas", "Bermuda", "Jersey", "Isle of Man",
    "Luxembourg", "Liechtenstein", "Monaco", "Singapore",
]


def safe_filename(title: str) -> str:
    """Wikipedia title -> safe local filename."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", title).strip("_")[:120] + ".txt"


def fetch_batch(titles):
    """Fetch up to 20 articles in a SINGLE API call. Returns dict[title -> text]."""
    params = {
        "action":      "query",
        "format":      "json",
        "titles":      "|".join(titles),
        "prop":        "extracts",
        "explaintext": True,
        "redirects":   1,
    }
    r = requests.get(WIKI_API, params=params,
                     headers={"User-Agent": USER_AGENT}, timeout=120)
    r.raise_for_status()
    data  = r.json()
    query = data.get("query", {})
    pages = query.get("pages", {})

    # Map: canonical title -> extract text
    extract_by_title = {}
    for page in pages.values():
        title   = page.get("title", "")
        extract = page.get("extract", "")
        if title and extract:
            extract_by_title[title] = extract

    # Resolve requested title -> canonical title via normalize/redirect chains
    normalized = {item["from"]: item["to"]
                  for item in query.get("normalized", [])}
    redirects  = {item["from"]: item["to"]
                  for item in query.get("redirects", [])}

    results = {}
    for original in titles:
        step1 = normalized.get(original, original)
        step2 = redirects.get(step1, step1)
        results[original] = extract_by_title.get(step2, "")
    return results


def main():
    needed, skipped = [], []
    for title in ARTICLES:
        path = OUT_DIR / safe_filename(title)
        if path.exists() and path.stat().st_size > 500:
            skipped.append(title)
        else:
            needed.append(title)

    total_batches = (len(needed) + BATCH_SIZE - 1) // BATCH_SIZE
    print(f"Articles total: {len(ARTICLES)}")
    print(f"Already have:   {len(skipped)}")
    print(f"To download:    {len(needed)}")
    print(f"Batches:        {total_batches}\n")

    ok = empty = fail = 0
    total_chars = sum((OUT_DIR / safe_filename(t)).stat().st_size for t in skipped)

    for batch_idx in range(0, len(needed), BATCH_SIZE):
        batch = needed[batch_idx:batch_idx + BATCH_SIZE]
        batch_num = batch_idx // BATCH_SIZE + 1
        print(f"--- Batch {batch_num}/{total_batches}  ({len(batch)} titles) ---")

        try:
            results = fetch_batch(batch)
        except Exception as e:
            print(f"  BATCH FAILED: {type(e).__name__}: {e}")
            fail += len(batch)
            continue

        for title in batch:
            text = results.get(title, "")
            if not text or len(text) < 500:
                empty += 1
                print(f"  EMPTY  {title}")
                continue
            (OUT_DIR / safe_filename(title)).write_text(text, encoding="utf-8")
            ok += 1
            total_chars += len(text)
            print(f"  OK     {title}  ({len(text):,} chars)")

        time.sleep(1)  # small breather between batches

    print("\n=== Summary ===")
    print(f"Downloaded:    {ok}")
    print(f"Already had:   {len(skipped)}")
    print(f"Empty:         {empty}")
    print(f"Failed:        {fail}")
    print(f"Total chars:   {total_chars:,}")
    print(f"Rough tokens:  ~{total_chars // 4:,}  (chars/4 estimate)")


if __name__ == "__main__":
    main()