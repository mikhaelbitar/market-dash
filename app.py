"""
app.py — Streamlit Dashboard
=============================
Run locally:
    streamlit run app.py

Deploy free (shareable public URL):
    1. Push both app.py + stock_dashboard.py to a GitHub repo
    2. Go to share.streamlit.io → connect repo → deploy
    3. Share the URL with friends

Auto-refreshes every 15 minutes by default.
"""

import time
import pandas as pd
import streamlit as st
from datetime import datetime

# Import the core data module (must be in the same folder)
from stock_dashboard import (
    build_table,
    fmt,
    safe_str,
    GROUP_ICONS,
    TODAY,
)

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="Market Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────
# STYLING
# ─────────────────────────────────────────────

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;600;800&display=swap');

  /* ── Base ── */
  html, body, [class*="css"] {
    background-color: #0a0e1a !important;
    color: #e2e8f0 !important;
    font-family: 'Syne', sans-serif;
  }

  /* ── Header ── */
  .dash-header {
    display: flex;
    align-items: baseline;
    gap: 18px;
    padding: 32px 0 8px 0;
    border-bottom: 1px solid #1e2d47;
    margin-bottom: 28px;
  }
  .dash-title {
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 2.1rem;
    color: #f0f4ff;
    letter-spacing: -0.5px;
    margin: 0;
  }
  .dash-subtitle {
    font-family: 'Space Mono', monospace;
    font-size: 0.78rem;
    color: #4a6fa5;
    margin: 0;
  }
  .dash-timestamp {
    font-family: 'Space Mono', monospace;
    font-size: 0.72rem;
    color: #334e68;
    margin-left: auto;
  }

  /* ── Section headers ── */
  .section-label {
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #4a6fa5;
    padding: 22px 0 6px 0;
    border-top: 1px solid #1a2540;
    margin-top: 10px;
  }

  /* ── Dataframe overrides ── */
  .stDataFrame {
    border: none !important;
  }
  .stDataFrame thead tr th {
    background-color: #0d1424 !important;
    color: #4a6fa5 !important;
    font-family: 'Space Mono', monospace !important;
    font-size: 0.65rem !important;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    border-bottom: 1px solid #1e2d47 !important;
  }
  .stDataFrame tbody tr td {
    font-family: 'Space Mono', monospace !important;
    font-size: 0.78rem !important;
    color: #c8d6e8 !important;
    border-bottom: 1px solid #111827 !important;
    background-color: #0a0e1a !important;
  }
  .stDataFrame tbody tr:hover td {
    background-color: #0f1829 !important;
  }

  /* ── Metric cards ── */
  .metric-row {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 24px;
  }
  .metric-card {
    background: #0d1424;
    border: 1px solid #1a2540;
    border-radius: 8px;
    padding: 14px 20px;
    min-width: 140px;
    flex: 1;
  }
  .metric-card .label {
    font-family: 'Space Mono', monospace;
    font-size: 0.6rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: #4a6fa5;
    margin-bottom: 4px;
  }
  .metric-card .value {
    font-family: 'Space Mono', monospace;
    font-size: 1.25rem;
    font-weight: 700;
    color: #f0f4ff;
  }
  .metric-card .change {
    font-family: 'Space Mono', monospace;
    font-size: 0.7rem;
    margin-top: 2px;
  }
  .pos { color: #22d3a0; }
  .neg { color: #f1545a; }
  .neu { color: #4a6fa5; }

  /* ── Refresh bar ── */
  .refresh-bar {
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: #334e68;
    text-align: right;
    padding: 8px 0 20px 0;
  }

  /* ── Sidebar ── */
  [data-testid="stSidebar"] {
    background-color: #080c18 !important;
    border-right: 1px solid #1a2540;
  }

  /* ── Scrollbar ── */
  ::-webkit-scrollbar { width: 4px; height: 4px; }
  ::-webkit-scrollbar-track { background: #080c18; }
  ::-webkit-scrollbar-thumb { background: #1e2d47; border-radius: 2px; }

  /* ── Hide Streamlit chrome ── */
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding-top: 0 !important; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# COLOUR HELPERS
# ─────────────────────────────────────────────

def colour_pct(val):
    """Return HTML-coloured % string."""
    if val is None:
        return '<span class="neu">N/A</span>'
    try:
        f    = float(val)
        sign = "+" if f > 0 else ""
        cls  = "pos" if f > 0 else ("neg" if f < 0 else "neu")
        return f'<span class="{cls}">{sign}{f:.2f}%</span>'
    except Exception:
        return '<span class="neu">N/A</span>'


def colour_upside(val):
    """Return HTML-coloured upside/downside string."""
    if val is None:
        return '<span class="neu">N/A</span>'
    try:
        f    = float(val)
        sign = "+" if f > 0 else ""
        cls  = "pos" if f > 0 else ("neg" if f < 0 else "neu")
        return f'<span class="{cls}">{sign}{f:.1f}%</span>'
    except Exception:
        return '<span class="neu">N/A</span>'


def consensus_badge(val):
    """Colour-code the consensus label."""
    if not val or val == "N/A":
        return '<span class="neu">N/A</span>'
    s   = str(val).lower()
    cls = "pos" if "buy" in s else ("neg" if "sell" in s or "underperform" in s else "neu")
    return f'<span class="{cls}">{val}</span>'


# ─────────────────────────────────────────────
# DATA LOADING (cached, refreshes every 15 min)
# ─────────────────────────────────────────────

REFRESH_SECONDS = 900  # 15 minutes

@st.cache_data(ttl=REFRESH_SECONDS)
def load_data():
    return build_table()


# ─────────────────────────────────────────────
# SIDEBAR — SETTINGS
# ─────────────────────────────────────────────

with st.sidebar:
    st.markdown("### ⚙️ Settings")
    refresh_min = st.slider("Auto-refresh (minutes)", 5, 60, 15, 5)
    st.markdown("---")
    st.markdown("### 📂 Groups")

    all_groups = list({
        **{"Macro": None, "Mag 7 ETF": None},
        **{g: None for g in ["Space (Top 5)", "Data Center (Top 5)",
                              "AI Chips (Top 5)", "AI Memory (Top 5)",
                              "Defence Stocks", "Indices", "Swedish Stocks"]},
    }.keys())

    selected_groups = st.multiselect(
        "Show groups",
        options=all_groups,
        default=all_groups,
    )

    show_aggregates = st.checkbox("Show aggregated rows", value=True)
    st.markdown("---")
    st.markdown("### 📥 Export")
    export_btn = st.button("Download CSV")
    st.markdown("---")
    st.markdown(
        '<div style="font-family:\'Space Mono\',monospace;font-size:0.6rem;'
        'color:#334e68;">Data: Yahoo Finance + FRED<br>Refreshes every '
        f'{refresh_min} min</div>',
        unsafe_allow_html=True
    )


# ─────────────────────────────────────────────
# LOAD DATA
# ─────────────────────────────────────────────

with st.spinner("Fetching market data…"):
    df = load_data()

fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ─────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────

st.markdown(f"""
<div class="dash-header">
  <div>
    <p class="dash-title">📈 Market Dashboard</p>
    <p class="dash-subtitle">Live returns &amp; analyst forecasts</p>
  </div>
  <div class="dash-timestamp">Last updated: {fetched_at}</div>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# TOP METRIC CARDS  (S&P500, OMX, 10Y, CPI)
# ─────────────────────────────────────────────

def get_row(ticker):
    rows = df[df["Ticker"] == ticker]
    return rows.iloc[0] if not rows.empty else None

def metric_card_html(label, price, daily, yearly):
    price_s  = safe_str(price) if price is not None else "N/A"
    daily_s  = colour_pct(daily)
    yearly_s = colour_pct(yearly)
    return f"""
    <div class="metric-card">
      <div class="label">{label}</div>
      <div class="value">{price_s}</div>
      <div class="change">1D {daily_s} &nbsp;|&nbsp; 1Y {yearly_s}</div>
    </div>"""

cards_html = '<div class="metric-row">'
for ticker, label in [("^GSPC","S&P 500"), ("^OMX","OMX 30"),
                       ("^TNX","10Y Treasury"), ("CPI","CPI")]:
    r = get_row(ticker)
    if r is not None:
        cards_html += metric_card_html(
            label,
            r.get("Current Price"),
            r.get("Daily %"),
            r.get("Yearly %"),
        )
cards_html += "</div>"
st.markdown(cards_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# EXPORT
# ─────────────────────────────────────────────

if export_btn:
    csv = df.to_csv(index=False).encode("utf-8")
    st.sidebar.download_button(
        label="💾 Save dashboard_output.csv",
        data=csv,
        file_name="dashboard_output.csv",
        mime="text/csv",
    )


# ─────────────────────────────────────────────
# RENDER EACH GROUP
# ─────────────────────────────────────────────

RETURN_COLS      = ["Daily %", "Weekly %", "Monthly %", "Yearly %"]
AGGREGATE_LABELS = [k for k in df["Category"].unique() if "(Aggregated)" in k or "(aggregated)" in str(k)]

def render_group(group_df: pd.DataFrame, title: str):
    """Render one group as a styled HTML table."""

    icon  = GROUP_ICONS.get(title, "•")
    label = f"{icon} {title}"

    st.markdown(f'<div class="section-label">{label}</div>', unsafe_allow_html=True)

    # Build HTML table
    cols = ["Ticker", "Name", "Currency", "Current Price",
            "Daily %", "Weekly %", "Monthly %", "Yearly %",
            "Mean Target", "Implied Upside", "Downside Consensus",
            "Consensus", "# Analysts"]

    thead = "".join(f"<th>{c}</th>" for c in cols)
    rows_html = ""

    for _, row in group_df.iterrows():
        is_agg = str(row.get("Ticker")) == "(aggregated)"
        style  = ' style="border-top:1px solid #1e2d47;opacity:0.75;"' if is_agg else ""

        def cell(col):
            v = row.get(col)
            if col in ("Daily %", "Weekly %", "Monthly %", "Yearly %"):
                return colour_pct(v)
            elif col == "Implied Upside":
                return colour_upside(v)
            elif col == "Downside Consensus":
                return colour_upside(v)
            elif col == "Consensus":
                return consensus_badge(v)
            elif col == "Current Price":
                return safe_str(v)
            elif col == "Mean Target":
                return safe_str(v)
            elif col == "# Analysts":
                return str(int(v)) if v is not None and pd.notna(v) else "N/A"
            else:
                return str(v) if v is not None else "N/A"

        tds = "".join(f"<td>{cell(c)}</td>" for c in cols)
        rows_html += f"<tr{style}>{tds}</tr>"

    table_html = f"""
    <div style="overflow-x:auto;margin-bottom:4px;">
    <table style="width:100%;border-collapse:collapse;font-family:'Space Mono',monospace;font-size:0.72rem;">
      <thead style="background:#0d1424;">
        <tr style="color:#4a6fa5;font-size:0.6rem;letter-spacing:0.1em;text-transform:uppercase;">
          {thead}
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
    </div>"""

    st.markdown(table_html, unsafe_allow_html=True)


# Determine which categories to show
all_cats = df["Category"].unique().tolist()

for cat in all_cats:
    # Filter: skip aggregates if turned off
    if "(Aggregated)" in cat and not show_aggregates:
        continue
    # Filter: skip groups not selected in sidebar
    # Map aggregate label back to base group
    base = cat.replace(" (Aggregated)", "").replace(" (aggregated)", "")
    if base not in selected_groups and cat not in selected_groups:
        continue

    group_df = df[df["Category"] == cat]
    render_group(group_df, cat)


# ─────────────────────────────────────────────
# FOOTER / NOTES
# ─────────────────────────────────────────────

st.markdown(f"""
<div class="refresh-bar">
  ⚡ Auto-refreshes every {refresh_min} min &nbsp;|&nbsp;
  Returns = % price change over period (not annualised) &nbsp;|&nbsp;
  BA.L quoted in GBp (pence) &nbsp;|&nbsp;
  Korean tickers in KRW &nbsp;|&nbsp;
  Analyst data: US stocks only &nbsp;|&nbsp;
  Data: Yahoo Finance + FRED &nbsp;|&nbsp;
  {fetched_at}
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# AUTO-REFRESH LOOP
# ─────────────────────────────────────────────

time.sleep(refresh_min * 60)
st.cache_data.clear()
st.rerun()
