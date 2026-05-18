"""
stock_dashboard.py
==================
Core data module — import this from app.py (Streamlit) or run standalone.

Requirements:
    pip install yfinance pandas requests streamlit

Standalone run:
    python stock_dashboard.py
"""

import warnings
warnings.filterwarnings("ignore")

import yfinance as yf
import pandas as pd
import requests

from io import StringIO
from datetime import datetime, timedelta


# ─────────────────────────────────────────────
# UNIVERSE DEFINITION
# ─────────────────────────────────────────────

UNIVERSE = {

    "Mag 7 ETF": {
        "MAGS": "Roundhill Mag 7 ETF",
    },

    "Space (Top 5)": {
        "RKLB": "Rocket Lab",
        "ASTS": "AST SpaceMobile",
        "LUNR": "Intuitive Machines",
        "PL":   "Planet Labs",
        "FLY":  "Firefly Aerospace",
    },

    "Data Center (Top 5)": {
        "EQIX": "Equinix",
        "DLR":  "Digital Realty",
        "IRM":  "Iron Mountain",
        "VRT":  "Vertiv",
        "CRWV": "CoreWeave",
    },

    "AI Chips (Top 5)": {
        "NVDA": "Nvidia",
        "AVGO": "Broadcom",
        "TSM":  "TSMC",
        "AMD":  "AMD",
        "QCOM": "Qualcomm",
    },

    "AI Memory (Top 5)": {
        "MU":        "Micron Technology",
        "005930.KS": "Samsung Electronics",
        "000660.KS": "SK Hynix",
        "WDC":       "Western Digital",
        "MRVL":      "Marvell Technology",
    },

    "Defence Stocks": {
        "SAAB-B.ST": "SAAB",
        "RHM.DE":    "Rheinmetall",
        "BA.L":      "BAE Systems",
        "LMT":       "Lockheed Martin",
        "RTX":       "RTX (Raytheon)",
    },

    "Indices": {
        "^GSPC": "S&P 500",
        "^OMX":  "OMX Stockholm 30",
    },

    "Swedish Stocks": {
        "LUG.ST": "Lundin Gold",
        "BOL.ST": "Boliden",
    },

    "Macro": {
        "^TNX": "10Y Treasury Yield",
    },
}

ALL_TICKERS = list(dict.fromkeys(
    t for group in UNIVERSE.values() for t in group
))

AGGREGATE_GROUPS = {
    "Space (Aggregated)":       list(UNIVERSE["Space (Top 5)"].keys()),
    "Data Center (Aggregated)": list(UNIVERSE["Data Center (Top 5)"].keys()),
    "AI Chips (Aggregated)":    list(UNIVERSE["AI Chips (Top 5)"].keys()),
    "AI Memory (Aggregated)":   list(UNIVERSE["AI Memory (Top 5)"].keys()),
    "Defence (Aggregated)":     list(UNIVERSE["Defence Stocks"].keys()),
}

CURRENCY_NOTES = {
    "SAAB-B.ST": "SEK",
    "RHM.DE":    "EUR",
    "BA.L":      "GBp",
    "LUG.ST":    "SEK",
    "BOL.ST":    "SEK",
    "^OMX":      "SEK",
    "005930.KS": "KRW",
    "000660.KS": "KRW",
}

# Group display order and emoji icons for the Streamlit UI
GROUP_ICONS = {
    "Macro":                    "🌍",
    "Mag 7 ETF":                "✨",
    "Space (Top 5)":            "🚀",
    "Space (Aggregated)":       "🚀",
    "Data Center (Top 5)":      "🏢",
    "Data Center (Aggregated)": "🏢",
    "AI Chips (Top 5)":         "🧠",
    "AI Chips (Aggregated)":    "🧠",
    "AI Memory (Top 5)":        "💾",
    "AI Memory (Aggregated)":   "💾",
    "Defence Stocks":           "🛡️",
    "Defence (Aggregated)":     "🛡️",
    "Indices":                  "📊",
    "Swedish Stocks":           "🇸🇪",
}


# ─────────────────────────────────────────────
# DATE HELPERS
# ─────────────────────────────────────────────

TODAY      = datetime.today()
ONE_DAY    = TODAY - timedelta(days=5)
ONE_WEEK   = TODAY - timedelta(weeks=1)
ONE_MONTH  = TODAY - timedelta(days=30)
ONE_YEAR   = TODAY - timedelta(days=365)
START_DATE = TODAY - timedelta(days=400)


# ─────────────────────────────────────────────
# SANITISE VALUES
# ─────────────────────────────────────────────

def _clean(val):
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except Exception:
        pass
    return val


# ─────────────────────────────────────────────
# PRICE RETURN CALCULATION
# ─────────────────────────────────────────────

def pct_change(series: pd.Series, periods_ago: datetime):
    try:
        series = series.dropna()
        if series.empty:
            return None
        latest_price = series.iloc[-1]
        past = series[series.index <= pd.Timestamp(periods_ago.date())]
        if past.empty:
            return None
        past_price = past.iloc[-1]
        if past_price == 0:
            return None
        result = (latest_price - past_price) / past_price * 100
        return round(float(result), 2)
    except Exception:
        return None


def fetch_price_returns(tickers: list):
    raw = yf.download(
        tickers,
        start=START_DATE.strftime("%Y-%m-%d"),
        end=TODAY.strftime("%Y-%m-%d"),
        auto_adjust=True,
        progress=False,
        threads=True,
    )
    if isinstance(raw.columns, pd.MultiIndex):
        close = raw["Close"]
    else:
        close = raw[["Close"]].rename(columns={"Close": tickers[0]})

    results = {}
    for ticker in tickers:
        if ticker not in close.columns:
            results[ticker] = {"daily": None, "weekly": None, "monthly": None, "yearly": None}
            continue
        s = close[ticker].dropna()
        results[ticker] = {
            "daily":   pct_change(s, ONE_DAY),
            "weekly":  pct_change(s, ONE_WEEK),
            "monthly": pct_change(s, ONE_MONTH),
            "yearly":  pct_change(s, ONE_YEAR),
        }
    return results


# ─────────────────────────────────────────────
# ANALYST DATA
# ─────────────────────────────────────────────

def fetch_analyst_data(ticker: str):
    empty = {
        "current_price": None, "mean_target": None,
        "high_target": None,   "low_target": None,
        "implied_upside": None, "downside_consensus": None,
        "consensus": None,     "n_analysts": None,
    }
    try:
        info          = yf.Ticker(ticker).info
        current_price = _clean(info.get("currentPrice") or info.get("regularMarketPrice"))
        mean_target   = _clean(info.get("targetMeanPrice"))
        high_target   = _clean(info.get("targetHighPrice"))
        low_target    = _clean(info.get("targetLowPrice"))
        n_analysts    = _clean(info.get("numberOfAnalystOpinions"))
        rec_raw       = info.get("recommendationKey", "") or ""
        consensus     = rec_raw.replace("_", " ").title() or None

        implied_upside     = None
        downside_consensus = None

        if current_price is not None and mean_target is not None:
            implied_upside = round((mean_target - current_price) / current_price * 100, 1)
        if current_price is not None and low_target is not None:
            downside_consensus = round((low_target - current_price) / current_price * 100, 1)

        return {
            "current_price":     round(float(current_price), 2) if current_price is not None else None,
            "mean_target":       round(float(mean_target), 2)   if mean_target   is not None else None,
            "high_target":       round(float(high_target), 2)   if high_target   is not None else None,
            "low_target":        round(float(low_target), 2)    if low_target    is not None else None,
            "implied_upside":    implied_upside,
            "downside_consensus": downside_consensus,
            "consensus":         consensus,
            "n_analysts":        int(n_analysts) if n_analysts is not None else None,
        }
    except Exception:
        return empty


# ─────────────────────────────────────────────
# CPI DATA
# ─────────────────────────────────────────────

def fetch_cpi():
    _empty = {
        "daily": None, "weekly": None, "monthly": None, "yearly": None,
        "current_price": None, "mean_target": None, "high_target": None,
        "low_target": None, "implied_upside": None, "downside_consensus": None,
        "consensus": "Macro Indicator", "n_analysts": None,
    }
    try:
        resp = requests.get(
            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL",
            timeout=10
        )
        if resp.status_code != 200:
            return _empty

        df = pd.read_csv(StringIO(resp.text))
        df.columns   = [c.strip() for c in df.columns]
        date_col     = next(c for c in df.columns if "DATE" in c.upper())
        value_col    = next(c for c in df.columns if c != date_col)
        df           = df.rename(columns={date_col: "date", value_col: "value"})
        df["date"]   = pd.to_datetime(df["date"])
        df["value"]  = pd.to_numeric(df["value"])
        df           = df.dropna().sort_values("date")

        latest        = df.iloc[-1]["value"]
        prev_month    = df.iloc[-2]["value"]
        cutoff        = df.iloc[-1]["date"] - timedelta(days=365)
        prior_rows    = df[df["date"] <= cutoff]
        yearly_change = None

        if not prior_rows.empty:
            prev_year     = prior_rows.iloc[-1]["value"]
            yearly_change = round((latest - prev_year) / prev_year * 100, 2)

        return {
            "daily": None, "weekly": None,
            "monthly": round((latest - prev_month) / prev_month * 100, 2),
            "yearly":  yearly_change,
            "current_price": round(float(latest), 2),
            "mean_target": None, "high_target": None, "low_target": None,
            "implied_upside": None, "downside_consensus": None,
            "consensus": "Macro Indicator", "n_analysts": None,
        }
    except Exception:
        return _empty


# ─────────────────────────────────────────────
# FORMATTING HELPERS
# ─────────────────────────────────────────────

def fmt(val, suffix="%", decimals=2):
    if val is None:
        return "N/A"
    try:
        f    = float(val)
        sign = "+" if f > 0 else ""
        return f"{sign}{f:.{decimals}f}{suffix}"
    except Exception:
        return "N/A"


def safe_str(v, decimals=2):
    try:
        return f"{float(v):.{decimals}f}"
    except Exception:
        return "N/A"


# ─────────────────────────────────────────────
# BUILD TABLE
# ─────────────────────────────────────────────

def build_table():
    price_data   = fetch_price_returns(ALL_TICKERS)
    analyst_data = {}

    for ticker in ALL_TICKERS:
        analyst_data[ticker] = fetch_analyst_data(ticker)

    cpi_data = fetch_cpi()
    rows     = []

    def add_row(category, ticker, name, p_data, a_data):
        rows.append({
            "Category":           category,
            "Ticker":             ticker,
            "Name":               name,
            "Currency":           CURRENCY_NOTES.get(ticker, "USD"),
            "Current Price":      a_data.get("current_price"),
            "Daily %":            p_data.get("daily"),
            "Weekly %":           p_data.get("weekly"),
            "Monthly %":          p_data.get("monthly"),
            "Yearly %":           p_data.get("yearly"),
            "Mean Target":        a_data.get("mean_target"),
            "High Target":        a_data.get("high_target"),
            "Low Target":         a_data.get("low_target"),
            "Implied Upside":     a_data.get("implied_upside"),
            "Downside Consensus": a_data.get("downside_consensus"),
            "Consensus":          a_data.get("consensus") or "N/A",
            "# Analysts":         a_data.get("n_analysts"),
        })

    add_row("Macro", "CPI", "US CPI Inflation", cpi_data, cpi_data)

    for group_name, tickers in UNIVERSE.items():
        for ticker, name in tickers.items():
            add_row(group_name, ticker, name,
                    price_data.get(ticker, {}),
                    analyst_data.get(ticker, {}))

    for agg_name, tickers in AGGREGATE_GROUPS.items():
        periods = ["daily", "weekly", "monthly", "yearly"]
        avg     = {}
        for period in periods:
            vals = [
                price_data[t][period]
                for t in tickers
                if price_data.get(t, {}).get(period) is not None
            ]
            avg[period] = round(sum(vals) / len(vals), 2) if vals else None

        rows.append({
            "Category":           agg_name,
            "Ticker":             "(aggregated)",
            "Name":               agg_name,
            "Currency":           "mixed",
            "Current Price":      None,
            "Daily %":            avg["daily"],
            "Weekly %":           avg["weekly"],
            "Monthly %":          avg["monthly"],
            "Yearly %":           avg["yearly"],
            "Mean Target":        None,
            "High Target":        None,
            "Low Target":         None,
            "Implied Upside":     None,
            "Downside Consensus": None,
            "Consensus":          "Equal-Weighted Avg",
            "# Analysts":         None,
        })

    return pd.DataFrame(rows)


# ─────────────────────────────────────────────
# STANDALONE CONSOLE DISPLAY
# ─────────────────────────────────────────────

def display_table(df: pd.DataFrame):
    W      = 150
    header = (
        f"  {'Ticker':<14} {'Name':<26} {'CCY':>5} {'Price':>10} "
        f"{'Daily':>8} {'Weekly':>8} {'Monthly':>9} {'Yearly':>9} "
        f"{'Target':>10} {'Upside':>8} {'Downside':>10} {'Consensus':<18} {'# Analysts'}"
    )
    print("\n" + "=" * W)
    print(f"  STOCK MARKET DASHBOARD   |   {TODAY.strftime('%A, %B %d, %Y')}")
    print("=" * W)

    for category in df["Category"].unique():
        group = df[df["Category"] == category]
        print(f"\n{'─' * W}")
        print(f"  {category.upper()}")
        print(f"{'─' * W}")
        print(header)
        print("  " + "─" * (W - 2))

        for _, row in group.iterrows():
            n_an = (
                str(int(row["# Analysts"]))
                if row["# Analysts"] is not None and pd.notna(row["# Analysts"])
                else "N/A"
            )
            print(
                f"  {str(row['Ticker']):<14} {str(row['Name']):<26} "
                f"{str(row.get('Currency','USD')):>5} {safe_str(row['Current Price']):>10} "
                f"{fmt(row['Daily %']):>8} {fmt(row['Weekly %']):>8} "
                f"{fmt(row['Monthly %']):>9} {fmt(row['Yearly %']):>9} "
                f"{safe_str(row['Mean Target']):>10} "
                f"{fmt(row['Implied Upside'], decimals=1):>8} "
                f"{fmt(row['Downside Consensus'], decimals=1):>10} "
                f"{str(row['Consensus']):<18} {n_an}"
            )

    print(f"\n{'=' * W}")


def export_csv(df, path="dashboard_output.csv"):
    df.to_csv(path, index=False)
    print(f"\n✅ Exported to: {path}")


if __name__ == "__main__":
    df = build_table()
    display_table(df)
    export_csv(df)
