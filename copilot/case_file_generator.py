"""
copilot/case_file_generator.py — Generate AML case file with progress callback support.
"""
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJ_ROOT / ".env")

from copilot.sanctions_matcher import match_entity
from pipelines.pipeline3_graphrag import run as graphrag_run

CACHE_PATH = PROJ_ROOT / "copilot" / "case_cache.json"


def compute_risk_score(transaction, sdn_sender, sdn_receiver, graphrag_answer):
    def sanctions_points(s):
        if s >= 95: return 70
        if s >= 85: return 50
        if s >= 75: return 30
        if s >= 65: return 15
        return 0

    score = 0
    signals = []
    if sdn_sender:
        top = sdn_sender[0]
        score += sanctions_points(top["score"])
        signals.append(f"Sender name matches OFAC SDN '{top['name']}' ({top['score']}% confidence, {top['program']})")
    if sdn_receiver:
        top = sdn_receiver[0]
        score += sanctions_points(top["score"])
        signals.append(f"Receiver name matches OFAC SDN '{top['name']}' ({top['score']}% confidence, {top['program']})")
    if transaction:
        amt = transaction.get("amount", 0)
        if amt > 10_000:
            score += 15
            signals.append(f"Amount ${amt:,.2f} exceeds $10K CTR threshold (31 CFR § 1010.311)")
        if transaction.get("newbalanceOrig") == 0 and transaction.get("oldbalanceOrg", 0) > 0:
            score += 15
            signals.append("Sender's account fully drained — placement-stage indicator")
        if transaction.get("oldbalanceDest", 0) == 0 and transaction.get("amount", 0) > 0:
            score += 10
            signals.append("Receiver account had zero balance — potential mule account")
        if amt > 100_000:
            score += 10
            signals.append("Single-transaction amount unusually large")
    ans = (graphrag_answer or "").lower()
    if any(s in ans for s in ["sar should be filed", "should file", "recommend filing", "warrants filing"]):
        score += 15
        signals.append("GraphRAG recommends SAR filing based on corpus")
    if "structuring" in ans or "smurfing" in ans:
        score += 5
        signals.append("Structuring/smurfing typology identified")
    if "trade-based" in ans or "tbml" in ans:
        score += 5
        signals.append("Trade-based money laundering indicators")
    return min(100, score), signals


def extract_citations(text):
    if not text:
        return []
    patterns = [
        r"31\s*CFR\s*§?\s*\d+\.\d+",
        r"31\s*C\.F\.R\.\s*§?\s*\d+\.\d+",
        r"31\s*U\.S\.C\.?\s*§?\s*\d+",
        r"BSA\s+§?\s*\d+",
        r"FinCEN\s+(?:Advisory|Guidance|FIN-\d{4}-[A-Z]+\d+)",
    ]
    found, seen = [], set()
    for p in patterns:
        for m in re.findall(p, text, re.IGNORECASE):
            key = m.strip().upper()
            if key not in seen:
                seen.add(key)
                found.append(m.strip())
    return found


def generate_sar_narrative(transaction, sdn_matches, graphrag_answer, risk_score):
    parts = [f"On {datetime.now().strftime('%B %d, %Y')}, the following activity was identified for compliance review."]
    if transaction:
        parts.append(
            f"A {transaction.get('type', 'transaction')} of ${transaction.get('amount', 0):,.2f} "
            f"was processed from account {transaction.get('nameOrig', 'unknown')} to account "
            f"{transaction.get('nameDest', 'unknown')}. The sender's balance moved from "
            f"${transaction.get('oldbalanceOrg', 0):,.2f} to ${transaction.get('newbalanceOrig', 0):,.2f}; "
            f"the receiver's balance moved from ${transaction.get('oldbalanceDest', 0):,.2f} to "
            f"${transaction.get('newbalanceDest', 0):,.2f}."
        )
    if sdn_matches:
        m = sdn_matches[0]
        parts.append(
            f"Counterparty name matches OFAC SDN entity '{m['name']}' "
            f"under the {m['program']} sanctions program at {m['score']}% fuzzy-match confidence. "
            f"This designation requires further screening and potential transaction blocking."
        )
    summary = (graphrag_answer or "").replace("\n", " ").strip()[:400]
    if summary:
        parts.append(f"Compliance analysis indicates: {summary}...")
    if risk_score >= 70:
        parts.append("Based on the combined risk signals, this activity warrants the filing of a Suspicious Activity Report (SAR) within 30 calendar days, pursuant to 31 CFR § 1020.320.")
    elif risk_score >= 40:
        parts.append("This activity warrants enhanced monitoring and analyst review pursuant to applicable BSA/AML procedures.")
    else:
        parts.append("This activity falls within expected transaction parameters and requires no immediate action.")
    return "\n\n".join(parts)


def _cache_key(transaction, entity_name, scenario):
    data = json.dumps({"transaction": transaction, "entity_name": entity_name, "scenario": scenario},
                      sort_keys=True, default=str)
    return hashlib.md5(data.encode()).hexdigest()


def _load_cache():
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_cache(cache):
    CACHE_PATH.write_text(json.dumps(cache, indent=2, default=str), encoding="utf-8")


def generate_case_file(transaction=None, entity_name=None, scenario=None, use_cache=True, progress=None):
    """Generate AML case file. Optional `progress` callable(str) for step-by-step UI."""
    _p = progress if progress else (lambda *a, **kw: None)

    if use_cache:
        cache = _load_cache()
        key = _cache_key(transaction, entity_name, scenario)
        if key in cache:
            _p("📋 Cache hit — returning previous investigation instantly")
            cached = cache[key]
            cached["from_cache"] = True
            return cached

    case = {
        "case_id": f"CASE-{int(time.time())}",
        "generated_at": datetime.now().isoformat(),
        "input_type": None, "input_data": None,
        "entity_check": {"sender_matches": [], "receiver_matches": []},
        "graphrag_analysis": "", "risk_score": 0, "risk_band": "",
        "risk_signals": [], "recommended_actions": [],
        "regulatory_citations": [], "sar_narrative": "",
        "latency_seconds": 0, "tokens": 0, "from_cache": False,
    }
    t0 = time.perf_counter()

    _p("🔍 Scanning 18,947 OFAC SDN entities for name matches…")
    if transaction:
        case["input_type"] = "transaction"
        case["input_data"] = transaction
        if transaction.get("nameOrig"):
            case["entity_check"]["sender_matches"] = match_entity(transaction["nameOrig"])
        if transaction.get("nameDest"):
            case["entity_check"]["receiver_matches"] = match_entity(transaction["nameDest"])
    elif entity_name:
        case["input_type"] = "entity"
        case["input_data"] = {"name": entity_name}
        case["entity_check"]["sender_matches"] = match_entity(entity_name)
    elif scenario:
        case["input_type"] = "scenario"
        case["input_data"] = {"scenario": scenario}
    else:
        raise ValueError("Must provide one of: transaction, entity_name, scenario")

    sender_m = case["entity_check"]["sender_matches"]
    receiver_m = case["entity_check"]["receiver_matches"]
    n_match = len(sender_m) + len(receiver_m)
    if n_match == 0:
        _p("   ✓ No OFAC SDN matches found — counterparties clean")
    else:
        top = (sender_m or receiver_m)[0]
        _p(f"   ⚠️  {n_match} potential match(es) — top: '{top['name']}' at {top['score']}% ({top['program']})")

    _p("🧠 Querying TigerGraph + 3.4M-token AML corpus via GraphRAG…")
    if transaction:
        desc = (
            f"A {transaction.get('type', 'transaction')} of ${transaction.get('amount', 0):,.2f} "
            f"from account {transaction.get('nameOrig', 'X')} to account {transaction.get('nameDest', 'Y')}. "
            f"Sender balance: ${transaction.get('oldbalanceOrg', 0):,.2f} -> ${transaction.get('newbalanceOrig', 0):,.2f}. "
            f"Receiver balance: ${transaction.get('oldbalanceDest', 0):,.2f} -> ${transaction.get('newbalanceDest', 0):,.2f}."
        )
        query = ("You are an AML compliance analyst. Analyze this transaction against FinCEN guidance. "
                 "Identify: (1) money laundering typologies, (2) whether a SAR should be filed, "
                 "(3) which CFR or BSA citations apply.\n\nTransaction: " + desc)
    elif entity_name:
        query = (f"You are an AML compliance analyst. The entity '{entity_name}' has been flagged. "
                 f"Provide background on AML/CFT considerations, due diligence requirements, "
                 f"and applicable regulatory citations.")
    else:
        query = ("You are an AML compliance analyst. Analyze this scenario for red flags and "
                 "recommend compliance actions with regulatory citations.\n\nScenario: " + scenario)

    try:
        result = graphrag_run(query, top_k=2)
        case["graphrag_analysis"] = result.get("answer", "")
        case["tokens"] = result.get("total_tokens", 0)
        _p(f"   ✓ Retrieved corpus evidence · {case['tokens']:,} tokens in {result.get('latency_seconds', 0):.1f}s")
    except Exception as e:
        case["graphrag_analysis"] = f"(GraphRAG error: {e})"
        _p(f"   ❌ GraphRAG error: {e}")

    _p("📊 Computing weighted risk score…")
    risk_score, signals = compute_risk_score(
        transaction, case["entity_check"]["sender_matches"],
        case["entity_check"]["receiver_matches"], case["graphrag_analysis"],
    )
    case["risk_score"] = risk_score
    case["risk_signals"] = signals
    if risk_score >= 70:
        case["risk_band"] = "HIGH"
        case["recommended_actions"] = [
            "File Suspicious Activity Report (SAR) within 30 calendar days per 31 CFR § 1020.320",
            "Freeze or restrict the account pending investigation",
            "Escalate to senior compliance officer for review",
            "Conduct Enhanced Due Diligence (EDD) on all parties",
        ]
    elif risk_score >= 40:
        case["risk_band"] = "MEDIUM"
        case["recommended_actions"] = [
            "Refer to compliance team for analyst review",
            "Document findings in case management system",
            "Monitor account for additional suspicious patterns",
        ]
    else:
        case["risk_band"] = "LOW"
        case["recommended_actions"] = ["No immediate action required", "Continue normal transaction monitoring"]
    band_emoji = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}[case["risk_band"]]
    _p(f"   ✓ Score: **{risk_score}/100** · Band: {band_emoji} **{case['risk_band']}** · {len(signals)} signal(s)")

    _p("📚 Extracting regulatory citations from corpus answer…")
    case["regulatory_citations"] = extract_citations(case["graphrag_analysis"])
    _p(f"   ✓ Found {len(case['regulatory_citations'])} regulatory citations")

    _p("📝 Drafting analyst-editable SAR narrative…")
    case["sar_narrative"] = generate_sar_narrative(
        transaction, sender_m + receiver_m, case["graphrag_analysis"], risk_score,
    )
    _p("   ✓ Narrative ready")

    case["latency_seconds"] = round(time.perf_counter() - t0, 2)

    if use_cache:
        cache = _load_cache()
        key = _cache_key(transaction, entity_name, scenario)
        cache[key] = case
        _save_cache(cache)

    return case


if __name__ == "__main__":
    print("Self-test:")
    txn = {
        "type": "CASH_OUT", "amount": 1_096_187.24,
        "nameOrig": "C77163673", "nameDest": "C644345897",
        "oldbalanceOrg": 1_096_187.24, "newbalanceOrig": 0.00,
        "oldbalanceDest": 0.00, "newbalanceDest": 1_096_187.24,
    }
    case = generate_case_file(transaction=txn, progress=lambda m: print(m))
    print(f"\nFinal: {case['risk_score']}/100 · {case['risk_band']}")