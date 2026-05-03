"""Auto-Quant Briefing — Streamlit dashboard entrypoint."""
from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from core.chart_builder import build_candlestick
from core.data_fetcher import (
    TickerNotFoundError,
    compute_metrics,
    fetch_history,
    fetch_news,
)
from core.llm_analyst import generate_briefing

load_dotenv()

st.set_page_config(
    page_title="Auto-Quant Briefing",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Sidebar — input controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("📈 Auto-Quant Briefing")
    st.caption("AI-augmented market scanner — yfinance + Plotly + Claude.")

    ticker = st.text_input(
        "Ticker symbol",
        value="SPY",
        help="Try SPY (S&P 500), QQQ (NASDAQ-100), BTC-USD, NVDA, or AAPL.",
    ).strip().upper()

    quick = st.radio(
        "Quick picks",
        ["SPY", "QQQ", "BTC-USD", "NVDA", "AAPL"],
        horizontal=True,
        index=None,
    )
    if quick:
        ticker = quick

    run = st.button("Generate Briefing", type="primary", use_container_width=True)

    st.divider()
    st.markdown(
        "**Stack**\n\n"
        "- `yfinance` — price + news\n"
        "- `pandas` — wrangling\n"
        "- `plotly` — candlesticks\n"
        "- `anthropic` — Claude LLM\n"
    )
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.warning("`ANTHROPIC_API_KEY` not detected. The LLM briefing will be skipped.")


# ---------------------------------------------------------------------------
# Main panel
# ---------------------------------------------------------------------------
st.title("Quant Briefing Dashboard")
st.caption(
    "Fuses 30 days of OHLCV market data with the latest news headlines, then asks "
    "Claude to write a structured analyst briefing — sentiment, downside, upside."
)

if not run:
    st.info(
        "Enter a ticker on the left and click **Generate Briefing**. "
        "Examples: `SPY` (S&P 500 ETF), `QQQ` (NASDAQ-100 ETF), `BTC-USD` (Bitcoin)."
    )
    st.stop()

if not ticker:
    st.error("Please enter a ticker symbol.")
    st.stop()


@st.cache_data(ttl=600, show_spinner=False)
def _load(ticker: str):
    df = fetch_history(ticker, days=30)
    metrics = compute_metrics(ticker, df)
    headlines = fetch_news(ticker, limit=8)
    return df, metrics, headlines


with st.spinner(f"Fetching market data for {ticker}…"):
    try:
        df, metrics, headlines = _load(ticker)
    except TickerNotFoundError as exc:
        st.error(f"❌ {exc}")
        st.stop()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Unexpected error while fetching data: {exc}")
        st.stop()

# --- KPI strip --------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Last Close", f"${metrics.last_close:,.2f}", f"{metrics.change_pct:+.2f}%")
k2.metric("30D High", f"${metrics.period_high:,.2f}")
k3.metric("30D Low", f"${metrics.period_low:,.2f}")
k4.metric("Trend vs SMA20", metrics.trend.title())

# --- Chart + briefing layout -----------------------------------------------
left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader("Interactive Candlestick")
    fig = build_candlestick(df, ticker)
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("AI Quant Briefing")
    if os.getenv("ANTHROPIC_API_KEY"):
        with st.spinner("Claude is drafting the briefing…"):
            try:
                briefing = generate_briefing(metrics, headlines)
                st.markdown(briefing)
            except Exception as exc:  # noqa: BLE001
                st.error(f"LLM call failed: {exc}")
    else:
        st.info(
            "Set `ANTHROPIC_API_KEY` in your `.env` file to enable the AI briefing. "
            "Headlines and chart are still available below."
        )

# --- Headlines feed ---------------------------------------------------------
st.divider()
st.subheader("📰 Recent Headlines (raw feed)")
if not headlines:
    st.write("_No recent headlines returned by yfinance for this ticker._")
else:
    for h in headlines:
        meta = " · ".join(filter(None, [h.get("publisher"), h.get("published")]))
        if h.get("link"):
            st.markdown(f"- [{h['title']}]({h['link']})  \n  <sub>{meta}</sub>", unsafe_allow_html=True)
        else:
            st.markdown(f"- {h['title']}  \n  <sub>{meta}</sub>", unsafe_allow_html=True)

st.caption(
    "Data: Yahoo Finance via `yfinance`. Briefing is AI-generated and not investment advice."
)
