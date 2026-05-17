"""
SanctionTrace Dashboard — Compliance Co-Pilot + benchmarks + live graph.
QYUDAL-style intelligence aesthetic.

Run with:
    streamlit run dashboard/app.py
"""
import json
import sys
import time as _time
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv

st.set_page_config(
    page_title="SanctionTrace — GraphRAG AML Co-Pilot",
    page_icon="🛡️",
    layout="wide",
)

PROJ_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJ_ROOT / ".env")
sys.path.insert(0, str(PROJ_ROOT))

RESULTS_PATH = PROJ_ROOT / "eval" / "results.json"
SCORES_PATH = PROJ_ROOT / "eval" / "scores.json"
BERT_PATH = PROJ_ROOT / "eval" / "bertscores.json"
PAYSIM_PATH = PROJ_ROOT / "eval" / "paysim_screening.json"

PIPELINE_LABELS = {
    "p1_llm_only": "P1: LLM-only",
    "p2_basic_rag": "P2: Basic RAG",
    "p3_graphrag": "P3: GraphRAG",
}
# Visual hierarchy: P1 baseline blue, P2 muted red (loser), P3 full pink (winner).
PIPELINE_COLORS = {
    "P1: LLM-only": "#6ea8fe",
    "P2: Basic RAG": "#c97070",
    "P3: GraphRAG": "#ff6b9d",
}
DIFFICULTY_ORDER = ["1-hop", "2-hop", "3-hop", "4-hop", "hybrid-graph-text"]

PLOTLY_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
}

# ============================================================
# CYBER CSS — QYUDAL aesthetic
# ============================================================
CYBER_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {
    background: #07091a !important;
    background-image:
      radial-gradient(ellipse at 20% 0%, rgba(110, 168, 254, 0.06) 0%, transparent 50%),
      radial-gradient(ellipse at 80% 100%, rgba(255, 107, 157, 0.05) 0%, transparent 50%);
}

h1, h2, h3, h4, h5 {
    font-family: 'JetBrains Mono', monospace !important;
    letter-spacing: 0.01em !important;
    color: #e4e6eb !important;
}
p, span, div, li { font-family: 'Inter', sans-serif; }

/* ------- MODULE LABEL (the strip that reads MODULE 0X — LIVE) ------- */
.module-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #6ea8fe;
    display: flex; align-items: center; gap: 12px;
    margin-bottom: 8px; margin-top: 8px;
}
.module-label-line {
    flex: 0 0 28px; height: 1px;
    background: linear-gradient(90deg, transparent, #6ea8fe);
}
.live-dot-css {
    width: 8px; height: 8px;
    background: #00ff88;
    border-radius: 50%;
    box-shadow: 0 0 10px #00ff88, 0 0 3px #00ff88;
    animation: livePulse 1.6s ease-in-out infinite;
    display: inline-block;
}
@keyframes livePulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.4; transform: scale(1.4); }
}

/* ------- TELEMETRY STRIP (under each module header) ------- */
.telemetry-strip {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: #94a3b8;
    letter-spacing: 0.04em;
    margin-bottom: 22px;
    margin-top: -10px;
    border-left: 2px solid rgba(110, 168, 254, 0.35);
    padding: 4px 0 4px 12px;
}
.telemetry-strip .tele-dot {
    color: #00ff88;
    text-shadow: 0 0 6px rgba(0, 255, 136, 0.6);
    margin-right: 8px;
}

/* ------- SECTION TITLES ------- */
.section-title {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 30px !important;
    font-weight: 700 !important;
    color: #ffffff !important;
    letter-spacing: -0.015em !important;
    margin-bottom: 6px !important;
    line-height: 1.15 !important;
}
.section-subtitle {
    color: #94a3b8 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 14px !important;
    margin-bottom: 14px !important;
    max-width: 850px !important;
    line-height: 1.6 !important;
}

/* ------- HERO ------- */
.hero-tag {
    display: inline-flex; align-items: center; gap: 10px;
    background: rgba(110, 168, 254, 0.08);
    border: 1px solid rgba(110, 168, 254, 0.2);
    color: #6ea8fe;
    padding: 6px 14px;
    border-radius: 999px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    font-weight: 600;
    margin-bottom: 16px;
}
.hero-title {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 56px !important;
    font-weight: 700 !important;
    color: #ffffff !important;
    line-height: 1.02 !important;
    letter-spacing: -0.025em !important;
    margin-bottom: 18px !important;
}
.hero-title .pink { color: #ff6b9d; }
.hero-subtitle {
    color: #94a3b8 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 17px !important;
    line-height: 1.55 !important;
    max-width: 780px !important;
    margin-bottom: 8px !important;
    font-weight: 400 !important;
}
.hero-telemetry {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: #6ea8fe;
    letter-spacing: 0.12em;
    margin-top: 22px;
    margin-bottom: 22px;
    text-transform: uppercase;
    opacity: 0.85;
}

/* ------- BUTTONS — flat terminal style, ghost with accent ------- */
button[kind="primary"] {
    background: transparent !important;
    border: 1px solid #ff6b9d !important;
    color: #ff6b9d !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-weight: 600 !important;
    letter-spacing: 0.18em !important;
    text-transform: uppercase !important;
    font-size: 11.5px !important;
    box-shadow: 0 0 14px rgba(255, 107, 157, 0.15) !important;
    transition: all 0.18s ease !important;
    border-radius: 4px !important;
    padding: 11px 22px !important;
}
button[kind="primary"]:hover {
    background: rgba(255, 107, 157, 0.1) !important;
    border-color: #ffffff !important;
    color: #ffffff !important;
    box-shadow: 0 0 24px rgba(255, 107, 157, 0.4) !important;
    transform: translateY(-1px);
}

/* ------- METRICS ------- */
[data-testid="stMetric"] {
    background: rgba(110, 168, 254, 0.04);
    border: 1px solid rgba(110, 168, 254, 0.12);
    border-radius: 8px;
    padding: 18px 16px;
}
[data-testid="stMetric"] [data-testid="stMetricLabel"] {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 9.5px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.18em !important;
    color: #94a3b8 !important;
}
[data-testid="stMetric"] [data-testid="stMetricValue"] {
    font-family: 'Inter', sans-serif !important;
    font-weight: 700 !important;
    color: #ffffff !important;
    font-size: 30px !important;
}

/* ------- DELTA BADGE (under the GraphRAG column header) ------- */
.delta-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    letter-spacing: 0.08em;
    color: #ff6b9d;
    background: rgba(255, 107, 157, 0.08);
    border: 1px solid rgba(255, 107, 157, 0.28);
    border-radius: 4px;
    padding: 7px 11px;
    margin-bottom: 14px;
    line-height: 1.45;
}
.delta-badge .delta-label {
    color: #94a3b8;
    text-transform: uppercase;
    letter-spacing: 0.18em;
    font-size: 9px;
    display: block;
    margin-bottom: 4px;
}

/* ------- RADIO BUTTONS ------- */
.stRadio label {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 12px !important;
    color: #e4e6eb !important;
    letter-spacing: 0.04em;
}

/* ------- INPUTS ------- */
.stTextInput input, .stNumberInput input, .stSelectbox > div > div, .stTextArea textarea {
    background: rgba(110, 168, 254, 0.04) !important;
    border: 1px solid rgba(110, 168, 254, 0.18) !important;
    color: #e4e6eb !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 13px !important;
    border-radius: 4px !important;
}

/* ------- CODE INLINE ------- */
code {
    background: rgba(110, 168, 254, 0.1) !important;
    color: #6ea8fe !important;
    border: 1px solid rgba(110, 168, 254, 0.18) !important;
    border-radius: 3px !important;
    font-family: 'JetBrains Mono', monospace !important;
    padding: 2px 6px !important;
    font-size: 12px !important;
}

/* ------- DIVIDERS ------- */
hr {
    border: none !important;
    border-top: 1px solid rgba(110, 168, 254, 0.12) !important;
    margin: 2.2rem 0 !important;
}

[data-testid="stCaptionContainer"] {
    color: #94a3b8 !important;
    font-family: 'Inter', sans-serif !important;
}

/* ------- ALERTS — keep accent palette ------- */
.stSuccess {
    background: rgba(0, 255, 136, 0.06) !important;
    border: 1px solid rgba(0, 255, 136, 0.25) !important;
    border-radius: 6px !important;
}
.stError {
    background: rgba(255, 107, 157, 0.06) !important;
    border: 1px solid rgba(255, 107, 157, 0.25) !important;
    border-radius: 6px !important;
}
.stInfo {
    background: rgba(110, 168, 254, 0.06) !important;
    border: 1px solid rgba(110, 168, 254, 0.2) !important;
    border-radius: 6px !important;
}

[data-testid="stExpander"] {
    background: rgba(110, 168, 254, 0.04) !important;
    border: 1px solid rgba(110, 168, 254, 0.12) !important;
    border-radius: 6px !important;
}

/* ------- COLUMN HEADER (used in MODULE 03) ------- */
.col-header {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 17px !important;
    font-weight: 700 !important;
    letter-spacing: 0.04em !important;
    margin-bottom: 4px !important;
}
.col-header-tag {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 9px !important;
    letter-spacing: 0.22em !important;
    text-transform: uppercase !important;
    margin-bottom: 14px !important;
    display: block !important;
}

/* ------- TOP NAV (sticky) ------- */
.st-top-nav {
    position: fixed;
    top: 0; left: 0; right: 0;
    z-index: 1000;
    background: rgba(7, 9, 26, 0.85);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border-bottom: 1px solid rgba(110, 168, 254, 0.12);
    padding: 14px 36px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-family: 'JetBrains Mono', monospace;
}
.st-top-nav .nav-logo {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 700;
    font-size: 15px;
    letter-spacing: 0.18em;
    color: #ffffff;
    text-decoration: none;
}
.st-top-nav .nav-links {
    display: flex;
    gap: 28px;
    align-items: center;
}
.st-top-nav .nav-links a {
    color: #94a3b8;
    text-decoration: none;
    font-size: 11.5px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    font-weight: 500;
    transition: color 0.15s ease;
}
.st-top-nav .nav-links a:hover {
    color: #ff6b9d;
}
.st-top-nav .nav-right {
    display: flex;
    align-items: center;
    gap: 18px;
}
.st-top-nav .nav-live {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    background: rgba(0, 255, 136, 0.06);
    border: 1px solid rgba(0, 255, 136, 0.22);
    color: #00ff88;
    padding: 5px 11px;
    border-radius: 100px;
    font-size: 9.5px;
    letter-spacing: 0.15em;
    font-weight: 600;
}
.st-top-nav .nav-live .live-pulse {
    width: 6px; height: 6px;
    border-radius: 50%;
    background: #00ff88;
    box-shadow: 0 0 8px #00ff88;
    animation: livePulse 1.6s ease-in-out infinite;
}
.st-top-nav .nav-cta {
    color: #ff6b9d;
    text-decoration: none;
    font-size: 11px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    font-weight: 600;
    border: 1px solid rgba(255, 107, 157, 0.4);
    padding: 7px 14px;
    border-radius: 4px;
    transition: all 0.18s ease;
}
.st-top-nav .nav-cta:hover {
    background: rgba(255, 107, 157, 0.1);
    border-color: #ffffff;
    color: #ffffff;
}

/* push main content below the sticky nav */
.stApp > header { display: none !important; }
.stApp [data-testid="stMain"] {
    padding-top: 80px !important;
}
.stApp .main .block-container,
.stApp [data-testid="stMain"] .block-container {
    padding-top: 1rem !important;
}

/* module anchor offset so jump links don't hide under nav */
.module-anchor {
    display: block;
    position: relative;
    top: -90px;
    visibility: hidden;
}

@media (max-width: 900px) {
    .st-top-nav { padding: 12px 18px; }
    .st-top-nav .nav-links { display: none; }
}

#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header { visibility: hidden; }
</style>
"""

st.markdown(CYBER_CSS, unsafe_allow_html=True)

# ============================================================
# TOP NAV — sticky, anchor-driven
# ============================================================
st.markdown(
    """
    <div class="st-top-nav">
      <a href="#top" class="nav-logo">
        <svg viewBox="0 0 32 32" width="20" height="20" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <line x1="16" y1="16" x2="6"  y2="8"  stroke="#7b6ef5" stroke-width="1.8" stroke-linecap="round"/>
          <line x1="16" y1="16" x2="26" y2="8"  stroke="#7b6ef5" stroke-width="1.8" stroke-linecap="round"/>
          <line x1="16" y1="16" x2="16" y2="26" stroke="#7b6ef5" stroke-width="1.8" stroke-linecap="round"/>
          <circle cx="6"  cy="8"  r="3" fill="#00ff88"/>
          <circle cx="26" cy="8"  r="3" fill="#00ff88"/>
          <circle cx="16" cy="26" r="3" fill="#ff6b9d"/>
          <circle cx="16" cy="16" r="4" fill="#7b6ef5" stroke="#e4e6eb" stroke-width="1"/>
        </svg>
        <span>SANCTIONTRACE</span>
      </a>
      <div class="nav-links">
        <a href="#module-1">Co-Pilot</a>
        <a href="#module-2">Graph</a>
        <a href="#module-3">Benchmark</a>
        <a href="#module-4">Per-Question</a>
      </div>
      <div class="nav-right">
        <span class="nav-live"><span class="live-pulse"></span>LIVE</span>
        <a href="https://github.com/YOUR_USERNAME/sanctiontrace" target="_blank" class="nav-cta">GitHub →</a>
      </div>
    </div>
    <a id="top" class="module-anchor"></a>
    """,
    unsafe_allow_html=True,
)


def module_header(num, title, subtitle, telemetry=None):
    st.markdown(
        f"""
        <a id="module-{num}" class="module-anchor"></a>
        <div class="module-label">
            <span class="module-label-line"></span>
            <span class="live-dot-css"></span>
            <span>MODULE {num:02d} — LIVE</span>
        </div>
        <div class="section-title">{title}</div>
        <div class="section-subtitle">{subtitle}</div>
        """,
        unsafe_allow_html=True,
    )
    if telemetry:
        st.markdown(
            f"<div class='telemetry-strip'><span class='tele-dot'>●</span>{telemetry}</div>",
            unsafe_allow_html=True,
        )


@st.cache_data
def load_data():
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    scores = json.loads(SCORES_PATH.read_text(encoding="utf-8"))
    bertscores = json.loads(BERT_PATH.read_text(encoding="utf-8"))
    return results, scores, bertscores


def build_query_df(results, scores):
    rows = []
    for r in results:
        qid = r["id"]
        for pname, pres in r.get("pipelines", {}).items():
            verdict = scores.get("by_question", {}).get(qid, {}).get(pname, {})
            rows.append({
                "qid": qid,
                "difficulty": r.get("difficulty", "?"),
                "pipeline": PIPELINE_LABELS.get(pname, pname),
                "pipeline_key": pname,
                "tokens": pres.get("total_tokens", 0),
                "latency": pres.get("latency_seconds", 0),
                "passed": verdict.get("passed", None),
            })
    return pd.DataFrame(rows)


def display_case_file(case):
    band = case.get("risk_band", "—")
    band_color = {"HIGH": "#ff6b9d", "MEDIUM": "#fbbf24", "LOW": "#00ff88"}.get(band, "#94a3b8")

    st.markdown(
        f"""
        <div class="module-label" style="margin-top:22px;">
            <span class="module-label-line"></span>
            <span>CASE FILE · {case['case_id']}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mc = st.columns(4)
    mc[0].metric("Risk Score", f"{case['risk_score']}/100")
    mc[1].markdown(
        f"<div style='padding-top:0.3rem;'>"
        f"<div style='font-family:JetBrains Mono;font-size:9.5px;letter-spacing:0.18em;"
        f"text-transform:uppercase;color:#94a3b8;'>Risk Band</div>"
        f"<div style='font-size:28px;font-weight:700;color:{band_color};margin-top:6px;'>"
        f"<span style='font-size:18px;vertical-align:middle;'>●</span> {band}</div></div>",
        unsafe_allow_html=True,
    )
    mc[2].metric("Generation Time", f"{case['latency_seconds']}s")
    mc[3].metric("Tokens used", f"{case['tokens']:,}")

    st.markdown("---")
    st.markdown("#### `[OFAC]` SDN Sanctions Check")
    sender_m = case["entity_check"]["sender_matches"]
    receiver_m = case["entity_check"]["receiver_matches"]
    if not sender_m and not receiver_m:
        st.success("No OFAC Specially Designated National (SDN) matches found.")
    else:
        if sender_m:
            st.error("**Sender name matches:**")
            for m in sender_m:
                st.markdown(f"- **{m['name']}** · {m['score']}% · Program: `{m['program']}` · Type: `{m['type']}`")
        if receiver_m:
            st.error("**Receiver name matches:**")
            for m in receiver_m:
                st.markdown(f"- **{m['name']}** · {m['score']}% · Program: `{m['program']}` · Type: `{m['type']}`")

    st.markdown("#### `[RISK]` Risk Signals")
    for sig in case["risk_signals"]:
        st.markdown(f"- {sig}")

    st.markdown("#### `[ACTIONS]` Recommended Actions")
    for action in case["recommended_actions"]:
        st.markdown(f"- {action}")

    if case["regulatory_citations"]:
        st.markdown("#### `[CITATIONS]` Regulatory Citations")
        cols = st.columns(min(4, len(case["regulatory_citations"])))
        for i, c in enumerate(case["regulatory_citations"]):
            cols[i % len(cols)].code(c, language=None)

    with st.expander("[SAR DRAFT] — analyst-editable narrative"):
        st.markdown(case["sar_narrative"])

    with st.expander("[ANALYSIS] — full GraphRAG output, corpus-grounded"):
        st.markdown(case["graphrag_analysis"])


results, scores, bertscores = load_data()
df = build_query_df(results, scores)

# ============================================================
# HERO
# ============================================================
st.markdown(
    """
    <div class="hero-tag">
        <span class="live-dot-css"></span>
        TIGERGRAPH GRAPHRAG INFERENCE HACKATHON · 2026
    </div>
    <div class="hero-title">
        AML compliance,<br/><span class="pink">graph-grounded.</span>
    </div>
    <div class="hero-subtitle">
        SanctionTrace screens financial transactions against FinCEN, OFAC, and BSA knowledge
        using a TigerGraph-backed retrieval pipeline. <b style="color:#e4e6eb;">+126% accuracy
        and −62% cost per correct answer vs vector RAG</b> on multi-hop AML reasoning —
        with regulatory citations baked in.
    </div>
    <div class="hero-telemetry">
        ● LIVE · TigerGraph 4.2 Savanna · Gemini 2.5 Flash-Lite · 3.4M-token corpus ·
        18,947 OFAC SDN entities indexed
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("---")

# ============================================================
# MODULE 01 — COMPLIANCE CO-PILOT
# ============================================================
module_header(
    1,
    "Compliance Co-Pilot",
    "Drop in a transaction, entity, or scenario. Get a complete AML case file — "
    "OFAC sanctions check, risk score, regulatory citations, SAR narrative — in 20 seconds.",
    telemetry="ACTIVE · OFAC SDN screen · BSA / FinCEN / OFAC retrieval · avg case 16.25s · 720× faster than 4-hr human analyst",
)

mode = st.radio(
    "Investigation type:",
    ["Transaction", "Entity name", "Custom scenario"],
    horizontal=True,
    key="copilot_mode",
)

inputs = {}

if mode == "Transaction":
    paysim_examples = []
    if PAYSIM_PATH.exists():
        paysim_data = json.loads(PAYSIM_PATH.read_text(encoding="utf-8"))
        paysim_examples = paysim_data.get("screenings", [])

    example_options = ["(custom — fill manually)"] + [
        f"{s['txn_id']} {'[FRAUD]' if s['transaction']['isFraud'] else '[CLEAN]'} "
        f"{s['transaction']['type']} ${s['transaction']['amount']:,.2f}"
        for s in paysim_examples[:10]
    ]
    pick = st.selectbox("Pre-fill from a PaySim example:", example_options)

    if pick != "(custom — fill manually)" and paysim_examples:
        idx = example_options.index(pick) - 1
        defaults = paysim_examples[idx]["transaction"]
    else:
        defaults = {
            "type": "TRANSFER", "amount": 250000.0,
            "nameOrig": "C12345678", "nameDest": "BANCO NACIONAL DE CUBA",
            "oldbalanceOrg": 250000.0, "newbalanceOrig": 0.0,
            "oldbalanceDest": 0.0, "newbalanceDest": 250000.0,
        }

    c1, c2 = st.columns(2)
    with c1:
        txn_type = st.selectbox(
            "Type",
            ["TRANSFER", "CASH_OUT", "CASH_IN", "PAYMENT", "DEBIT"],
            index=["TRANSFER", "CASH_OUT", "CASH_IN", "PAYMENT", "DEBIT"].index(defaults["type"])
            if defaults["type"] in ["TRANSFER", "CASH_OUT", "CASH_IN", "PAYMENT", "DEBIT"] else 0,
        )
        amount = st.number_input("Amount ($)", min_value=0.0, value=float(defaults["amount"]), step=1000.0)
        nameOrig = st.text_input("Sender (account ID or name)", value=str(defaults["nameOrig"]))
        nameDest = st.text_input("Receiver (account ID or name)", value=str(defaults["nameDest"]))
    with c2:
        oldOrg = st.number_input("Sender balance — before", min_value=0.0, value=float(defaults["oldbalanceOrg"]))
        newOrg = st.number_input("Sender balance — after", min_value=0.0, value=float(defaults["newbalanceOrig"]))
        oldDest = st.number_input("Receiver balance — before", min_value=0.0, value=float(defaults["oldbalanceDest"]))
        newDest = st.number_input("Receiver balance — after", min_value=0.0, value=float(defaults["newbalanceDest"]))

    inputs = {
        "type": txn_type, "amount": amount,
        "nameOrig": nameOrig, "nameDest": nameDest,
        "oldbalanceOrg": oldOrg, "newbalanceOrig": newOrg,
        "oldbalanceDest": oldDest, "newbalanceDest": newDest,
    }
elif mode == "Entity name":
    inputs = {"entity_name": st.text_input(
        "Entity name to investigate:",
        value="BANCO NACIONAL DE CUBA",
        help="Try 'Rosneft', 'Banco Nacional de Cuba', or any counterparty.",
    )}
else:
    inputs = {"scenario": st.text_area(
        "Describe the situation:",
        value="A customer has been making 12 cash deposits between $8,500 and $9,500 each across 4 different bank branches in 5 days, totaling $108,000. The customer has no clear source-of-funds documentation.",
        height=130,
    )}

if st.button("Generate Case File  →", type="primary", key="copilot_btn"):
    with st.status("> Investigating…", expanded=True) as status:
        try:
            from copilot.case_file_generator import generate_case_file

            def _progress(msg):
                st.markdown(msg)

            if mode == "Transaction":
                case = generate_case_file(transaction=inputs, progress=_progress)
            elif mode == "Entity name":
                case = generate_case_file(entity_name=inputs["entity_name"], progress=_progress)
            else:
                case = generate_case_file(scenario=inputs["scenario"], progress=_progress)

            label = "✓ Investigation complete" if not case.get("from_cache") else "✓ Returned from cache (instant)"
            status.update(label=label, state="complete", expanded=False)
        except Exception as e:
            status.update(label=f"✗ Failed: {e}", state="error")
            st.stop()
    display_case_file(case)

st.markdown("---")

# ============================================================
# MODULE 02 — KNOWLEDGE GRAPH EXPLORER (LIVE TIGERGRAPH)
# ============================================================
module_header(
    2,
    "Knowledge Graph Explorer",
    "Browse the live TigerGraph knowledge graph. Every node, every edge is queried in real time "
    "from a 3.4M-token AML corpus. Click any node to focus its neighborhood.",
    telemetry="LIVE · graph: SanctionTrace · TigerGraph 4.2 Savanna · REST 2-hop traversal · Entity → DocumentChunk → Entity",
)

GRAPH_TOPICS = [
    "money-laundering", "ofac", "iran", "sanctions",
    "sanctions-violations", "gold-laundering-scheme",
    "fincen-114", "additional-sanctions-lists",
]

col_t1, col_t2 = st.columns([4, 1])
with col_t1:
    selected_topic = st.selectbox("Pick a topic:", GRAPH_TOPICS, key="graph_topic")
with col_t2:
    st.write("")
    st.write("")
    explore_clicked = st.button(
        "Explore Network  →", type="primary",
        use_container_width=True, key="graph_btn",
    )

if explore_clicked:
    import streamlit.components.v1 as components
    from copilot.graph_explorer import build_neighborhood
    from dashboard.graph_viz import render_graph_html

    graph_data = None
    with st.status(f"> Querying TigerGraph for '{selected_topic}'...", expanded=True) as status:
        st.markdown("- Connecting to TigerGraph Savanna REST API...")
        st.markdown("- Endpoint: `/restpp/graph/SanctionTrace/edges/Entity/{id}/reverse_CONTAINS_ENTITY`")
        st.markdown("- Traversing 2-hop: Entity → DocumentChunk → Entity...")
        t0 = _time.perf_counter()
        graph_data = build_neighborhood(selected_topic, max_chunks=8, max_neighbors=12)
        elapsed = _time.perf_counter() - t0
        if graph_data:
            n_calls = 1 + 1 + min(8, len(graph_data.get('nodes', [])))
            st.markdown(
                f"- ✓ Returned **{len(graph_data['nodes'])} entities** + "
                f"**{len(graph_data['edges'])} edges** in **{elapsed:.2f}s** "
                f"({n_calls} REST calls)"
            )
            status.update(
                label=f"✓ Live from TigerGraph · {elapsed:.2f}s · {n_calls} REST calls",
                state="complete", expanded=False,
            )
        else:
            status.update(label="✗ No data", state="error")

    if graph_data and graph_data["nodes"]:
        html = render_graph_html(graph_data, height_px=620)
        components.html(html, height=660, scrolling=False)
    else:
        st.error("No data found for that entity.")

st.markdown("---")

# ============================================================
# MODULE 03 — PIPELINE BENCHMARK (with visual hierarchy)
# ============================================================
module_header(
    3,
    "Pipeline Comparison — 40-Question Benchmark",
    "Three pipelines, 40 hand-curated multi-hop AML questions, LLM-Judge + BERTScore evaluation.",
    telemetry="BENCHMARKED · 40 questions · LLM-Judge + BERTScore F1 · Gemini 2.5 Flash-Lite · runs are reproducible",
)

# Per-pipeline visual styling: dim the loser, hero the winner.
COL_STYLING = {
    "p1_llm_only":  {"color": "#6ea8fe", "tag": "BASELINE",  "opacity": 1.0},
    "p2_basic_rag": {"color": "#c97070", "tag": "LOSER",     "opacity": 0.85},
    "p3_graphrag":  {"color": "#ff6b9d", "tag": "WINNER",    "opacity": 1.0},
}

cols = st.columns(3)
for i, pname in enumerate(["p1_llm_only", "p2_basic_rag", "p3_graphrag"]):
    sub = df[df["pipeline_key"] == pname]
    summary = scores.get("summary", {}).get(pname, {})
    bert_summary = bertscores.get("summary", {}).get(pname, {})
    style = COL_STYLING[pname]
    with cols[i]:
        label = PIPELINE_LABELS[pname]
        st.markdown(
            f"<div class='col-header' style='color:{style['color']};'>{label}</div>"
            f"<span class='col-header-tag' style='color:{style['color']};opacity:0.85;'>"
            f"— {style['tag']}</span>",
            unsafe_allow_html=True,
        )

        if pname == "p3_graphrag":
            st.markdown(
                "<div class='delta-badge'>"
                "<span class='delta-label'>vs Basic RAG</span>"
                "<b>+126% accuracy</b> · <b>−52% tok/correct</b> · <b>+68% BERT F1</b>"
                "</div>",
                unsafe_allow_html=True,
            )
        elif pname == "p2_basic_rag":
            st.markdown(
                "<div class='delta-badge' style='color:#c97070;"
                "background:rgba(201,112,112,0.08);border-color:rgba(201,112,112,0.28);'>"
                "<span class='delta-label' style='color:#94a3b8;'>vs GraphRAG</span>"
                "<b>−30 pts accuracy</b> · <b>3× more tokens / correct</b>"
                "</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div class='delta-badge' style='color:#6ea8fe;"
                "background:rgba(110,168,254,0.08);border-color:rgba(110,168,254,0.28);'>"
                "<span class='delta-label' style='color:#94a3b8;'>baseline</span>"
                "<b>no retrieval</b> · pure parametric LLM"
                "</div>",
                unsafe_allow_html=True,
            )

        st.metric("Avg tokens / query", f"{int(sub['tokens'].mean()):,}")
        st.metric("Avg latency", f"{sub['latency'].mean():.2f}s")
        pc, tot = summary.get("passed", 0), summary.get("total", 0)
        rate = (pc / tot * 100) if tot else 0
        st.metric("LLM-Judge pass rate", f"{rate:.1f}%", f"{pc}/{tot}")
        st.metric("BERTScore F1", f"{bert_summary.get('avg_f1', 0):.3f}")
        tpc = int(sub["tokens"].mean() / (rate / 100)) if rate else 0
        st.metric("Tokens per correct", f"{tpc:,}")

st.markdown("---")

# ============================================================
# CHARTS
# ============================================================
st.markdown(
    "<div class='section-title' style='font-size:20px;margin-bottom:14px;'>"
    "Avg Tokens per Query</div>",
    unsafe_allow_html=True,
)
agg = df.groupby("pipeline")["tokens"].mean().reset_index()
agg["pipeline"] = pd.Categorical(
    agg["pipeline"],
    categories=[PIPELINE_LABELS[p] for p in ["p1_llm_only", "p2_basic_rag", "p3_graphrag"]],
    ordered=True,
)
agg = agg.sort_values("pipeline")
fig_t = px.bar(
    agg, x="pipeline", y="tokens",
    color="pipeline", color_discrete_map=PIPELINE_COLORS,
    text=agg["tokens"].astype(int).astype(str),
)
fig_t.update_traces(
    textposition="outside",
    textfont=dict(family="JetBrains Mono", color="#e4e6eb", size=12),
    marker_line_width=0,
    hovertemplate="<b>%{x}</b><br>%{y:,.0f} tokens<extra></extra>",
)
fig_t.update_layout(
    showlegend=False, height=380,
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="JetBrains Mono", color="#e4e6eb", size=12),
    yaxis=dict(
        gridcolor="rgba(110,168,254,0.08)",
        zerolinecolor="rgba(110,168,254,0.15)",
        title=dict(text="Tokens", font=dict(size=11, color="#94a3b8")),
        tickfont=dict(color="#94a3b8", size=11),
    ),
    xaxis=dict(
        title="",
        tickfont=dict(color="#e4e6eb", size=13),
    ),
    margin=dict(l=40, r=20, t=20, b=40),
    hoverlabel=dict(
        bgcolor="rgba(20,26,45,0.95)",
        bordercolor="rgba(110,168,254,0.4)",
        font=dict(family="JetBrains Mono", color="#e4e6eb"),
    ),
)
st.plotly_chart(fig_t, use_container_width=True, config=PLOTLY_CONFIG)

st.markdown(
    "<div class='section-title' style='font-size:20px;margin-bottom:14px;'>"
    "Accuracy by Difficulty</div>",
    unsafe_allow_html=True,
)
diff_rows = []
for pname in ["p1_llm_only", "p2_basic_rag", "p3_graphrag"]:
    bd = scores.get("summary", {}).get(pname, {}).get("by_difficulty", {})
    for diff, dd in bd.items():
        rate = (dd["passed"] / dd["total"] * 100) if dd["total"] else 0
        diff_rows.append({
            "pipeline": PIPELINE_LABELS[pname],
            "difficulty": diff,
            "pass_rate": rate,
            "fraction": f"{dd['passed']}/{dd['total']}",
        })
ddf = pd.DataFrame(diff_rows)
ddf["difficulty"] = pd.Categorical(ddf["difficulty"], categories=DIFFICULTY_ORDER, ordered=True)
ddf = ddf.sort_values(["difficulty", "pipeline"])
fig_d = px.bar(
    ddf, x="difficulty", y="pass_rate", color="pipeline",
    color_discrete_map=PIPELINE_COLORS, barmode="group",
    text="fraction",
)
fig_d.update_traces(
    textposition="outside",
    textfont=dict(family="JetBrains Mono", color="#e4e6eb", size=11),
    marker_line_width=0,
    hovertemplate="<b>%{x}</b><br>%{fullData.name}<br>%{y:.0f}%<extra></extra>",
)
fig_d.update_layout(
    height=440, yaxis_range=[0, 115],
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="JetBrains Mono", color="#e4e6eb", size=12),
    yaxis=dict(
        gridcolor="rgba(110,168,254,0.08)",
        zerolinecolor="rgba(110,168,254,0.15)",
        title=dict(text="Pass rate (%)", font=dict(size=11, color="#94a3b8")),
        tickfont=dict(color="#94a3b8", size=11),
    ),
    xaxis=dict(
        title="",
        tickfont=dict(color="#e4e6eb", size=13),
    ),
    legend=dict(
        font=dict(color="#e4e6eb", family="JetBrains Mono", size=11),
        bgcolor="rgba(0,0,0,0)",
        title=dict(text=""),
        orientation="h",
        yanchor="bottom", y=1.02,
        xanchor="right", x=1,
    ),
    margin=dict(l=40, r=20, t=40, b=40),
    hoverlabel=dict(
        bgcolor="rgba(20,26,45,0.95)",
        bordercolor="rgba(110,168,254,0.4)",
        font=dict(family="JetBrains Mono", color="#e4e6eb"),
    ),
)
st.plotly_chart(fig_d, use_container_width=True, config=PLOTLY_CONFIG)

st.markdown("---")

# ============================================================
# MODULE 04 — PER-QUESTION EXPLORER
# ============================================================
module_header(
    4,
    "Per-Question Explorer",
    "Pick any of the 40 benchmark questions and see all three pipelines side-by-side. "
    "Watch where Basic RAG fails and GraphRAG succeeds.",
    telemetry="LIVE · 40 questions · side-by-side · judge reasoning + BERTScore F1 surfaced per pipeline",
)

q_options = [f"{r['id']} [{r.get('difficulty', '?')}] — {r['question'][:90]}" for r in results]
sel = st.selectbox("Question:", q_options, index=10, key="q_select")
sel_qid = sel.split(" ")[0]
sel_row = next(r for r in results if r["id"] == sel_qid)

st.markdown(f"**Question:** {sel_row['question']}")
st.markdown(f"**Difficulty:** `{sel_row.get('difficulty', '?')}`")
with st.expander("[GROUND TRUTH]"):
    st.markdown(sel_row.get("ground_truth", ""))

ecols = st.columns(3)
for i, pname in enumerate(["p1_llm_only", "p2_basic_rag", "p3_graphrag"]):
    pres = sel_row.get("pipelines", {}).get(pname, {})
    verdict = scores.get("by_question", {}).get(sel_qid, {}).get(pname, {})
    bert_q = bertscores.get("by_question", {}).get(sel_qid, {}).get(pname, {})
    with ecols[i]:
        label = PIPELINE_LABELS[pname]
        color = PIPELINE_COLORS[label]
        passed = verdict.get("passed", None)
        if passed:
            badge = "<span style='color:#00ff88;font-family:JetBrains Mono;font-weight:700;'>● PASS</span>"
        elif passed is False:
            badge = "<span style='color:#ff6b9d;font-family:JetBrains Mono;font-weight:700;'>● FAIL</span>"
        else:
            badge = "<span style='color:#94a3b8;font-family:JetBrains Mono;'>○ —</span>"
        st.markdown(
            f"<div class='col-header' style='color:{color};'>{label}</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"{badge} <span style='color:#94a3b8;font-family:JetBrains Mono;font-size:12px;'>"
            f"· {pres.get('total_tokens', 0):,} tok · "
            f"F1: {bert_q.get('f1', 0):.3f} · {pres.get('latency_seconds', 0):.1f}s</span>",
            unsafe_allow_html=True,
        )
        st.markdown("---")
        ans = pres.get("answer") or "_(no answer)_"
        st.markdown(ans)
        if verdict.get("reason"):
            with st.expander("Judge reasoning"):
                st.caption(verdict["reason"])

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#5a6478;font-family:JetBrains Mono;"
    "font-size:11px;letter-spacing:0.18em;text-transform:uppercase;padding:24px 0;'>"
    "SANCTIONTRACE · TIGERGRAPH GRAPHRAG INFERENCE HACKATHON · "
    "BUILT BY AKANSHA MISHRA"
    "</div>",
    unsafe_allow_html=True,
)