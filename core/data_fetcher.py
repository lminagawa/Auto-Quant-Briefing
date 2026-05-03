"""Market data and news ingestion via yfinance.

Pulls 30-day OHLCV history and recent news headlines for a given ticker.
Designed to be deterministic and to fail loudly on bad input so the
Streamlit layer can surface clear error messages to the user.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional

import pandas as pd
import yfinance as yf


class TickerNotFoundError(ValueError):
    """Raised when yfinance returns no usable data for a symbol."""


@dataclass
class PriceMetrics:
    """Snapshot of the most recent price action for the LLM prompt."""

    ticker: str
    last_close: float
    prev_close: float
    change_pct: float
    period_high: float
    period_low: float
    avg_volume: float
    sma_20: Optional[float]
    trend: str  # "uptrend" | "downtrend" | "sideways"

    def as_prompt_block(self) -> str:
        sma_line = (
            f"- 20-day SMA: ${self.sma_20:,.2f}" if self.sma_20 is not None else "- 20-day SMA: n/a"
        )
        return (
            f"Ticker: {self.ticker}\n"
            f"- Last close: ${self.last_close:,.2f}\n"
            f"- Previous close: ${self.prev_close:,.2f}\n"
            f"- 1-day change: {self.change_pct:+.2f}%\n"
            f"- 30-day high: ${self.period_high:,.2f}\n"
            f"- 30-day low: ${self.period_low:,.2f}\n"
            f"- Avg daily volume: {self.avg_volume:,.0f}\n"
            f"{sma_line}\n"
            f"- Recent trend (vs SMA20): {self.trend}"
        )


def fetch_history(ticker: str, days: int = 30) -> pd.DataFrame:
    """Fetch the last `days` days of OHLCV data for `ticker`.

    Adds a 20-day simple moving average column (`SMA20`) to support charting
    even when only ~30 calendar days are returned (the SMA will be NaN for the
    earliest rows, which Plotly skips automatically).
    """
    symbol = ticker.strip().upper()
    if not symbol:
        raise TickerNotFoundError("Ticker symbol must not be empty.")

    end = datetime.utcnow()
    # Pull a wider window so SMA20 has enough lookback to populate.
    start = end - timedelta(days=max(days, 30) + 40)

    df = yf.download(
        symbol,
        start=start.strftime("%Y-%m-%d"),
        end=end.strftime("%Y-%m-%d"),
        progress=False,
        auto_adjust=False,
    )

    if df is None or df.empty:
        raise TickerNotFoundError(
            f"No price data returned for '{symbol}'. Check the ticker spelling."
        )

    # yfinance can return a MultiIndex on columns when a single ticker is
    # passed; flatten it so downstream code can reference plain column names.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.rename_axis("Date").reset_index()
    df["SMA20"] = df["Close"].rolling(window=20, min_periods=1).mean()

    # Trim back to the requested display window after SMA is computed.
    cutoff = end - timedelta(days=days)
    df = df[df["Date"] >= pd.Timestamp(cutoff.date())].reset_index(drop=True)

    if df.empty:
        raise TickerNotFoundError(
            f"'{symbol}' returned data, but none within the last {days} days."
        )
    return df


def fetch_news(ticker: str, limit: int = 8) -> List[dict]:
    """Return up to `limit` recent news headlines for `ticker`.

    yfinance's news payload schema has shifted across versions. We normalize
    each entry into `{title, publisher, link, published}` and silently drop
    entries that lack a usable title.
    """
    symbol = ticker.strip().upper()
    try:
        raw = yf.Ticker(symbol).news or []
    except Exception:  # noqa: BLE001 - upstream library raises bare Exception
        raw = []

    cleaned: List[dict] = []
    for item in raw[:limit]:
        # Newer yfinance wraps fields under "content"; older versions are flat.
        content = item.get("content", item) if isinstance(item, dict) else {}
        title = content.get("title") or item.get("title")
        if not title:
            continue

        publisher = (
            content.get("provider", {}).get("displayName")
            if isinstance(content.get("provider"), dict)
            else None
        ) or item.get("publisher") or "Unknown"

        link = (
            content.get("canonicalUrl", {}).get("url")
            if isinstance(content.get("canonicalUrl"), dict)
            else None
        ) or item.get("link") or ""

        published = content.get("pubDate") or item.get("providerPublishTime") or ""
        if isinstance(published, (int, float)):
            published = datetime.utcfromtimestamp(published).strftime("%Y-%m-%d %H:%M UTC")

        cleaned.append(
            {
                "title": title,
                "publisher": publisher,
                "link": link,
                "published": str(published),
            }
        )
    return cleaned


def compute_metrics(ticker: str, df: pd.DataFrame) -> PriceMetrics:
    """Derive a compact price summary from a history DataFrame."""
    if df.empty or len(df) < 2:
        raise TickerNotFoundError("Not enough price rows to compute metrics.")

    last_close = float(df["Close"].iloc[-1])
    prev_close = float(df["Close"].iloc[-2])
    change_pct = (last_close - prev_close) / prev_close * 100 if prev_close else 0.0
    sma_20 = df["SMA20"].iloc[-1]
    sma_value = float(sma_20) if pd.notna(sma_20) else None

    if sma_value is None:
        trend = "sideways"
    elif last_close > sma_value * 1.01:
        trend = "uptrend"
    elif last_close < sma_value * 0.99:
        trend = "downtrend"
    else:
        trend = "sideways"

    return PriceMetrics(
        ticker=ticker.upper(),
        last_close=last_close,
        prev_close=prev_close,
        change_pct=change_pct,
        period_high=float(df["High"].max()),
        period_low=float(df["Low"].min()),
        avg_volume=float(df["Volume"].mean()),
        sma_20=sma_value,
        trend=trend,
    )
