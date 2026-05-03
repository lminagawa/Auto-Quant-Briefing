# Auto-Quant Briefing 📈

> **An AI-augmented market scanner that fuses live OHLCV data with breaking news headlines and asks Claude to write a structured analyst briefing — every time you click a button.**

Auto-Quant Briefing is a Streamlit dashboard that demonstrates how a modern data engineer can stitch together a *real-time market data pipeline*, an *interactive visualization layer*, and an *LLM-powered reasoning step* into a single self-serve tool. It is designed as a portfolio piece that highlights the skills required to build production-grade, RAG-style applications on top of public financial data.

---

## ✨ What it does

1. **You type a ticker** — `SPY`, `QQQ`, `BTC-USD`, `NVDA`, anything Yahoo Finance recognizes.
2. **The backend fetches** the last 30 days of OHLCV history *and* the latest news headlines via `yfinance`.
3. **Plotly renders** a fully interactive candlestick chart with a 20-day SMA overlay and a colored volume panel.
4. **Claude reads** the structured price metrics + the unstructured news headlines and writes a strict, three-section markdown briefing: *Key Market Sentiment*, *Downside Risks*, *Upside Opportunities*.
5. **Streamlit lays it all out** in a clean two-column dashboard with KPI cards, the chart, the AI briefing, and the raw headline feed for transparency.

---

## 🏛️ Architecture

```
┌─────────────────────┐      ┌──────────────────────┐      ┌──────────────────────┐
│   Streamlit UI      │      │   Data Pipeline      │      │   LLM Analyst        │
│   (app.py)          │ ───▶ │   core/data_fetcher  │ ───▶ │   core/llm_analyst   │
│                     │      │   (yfinance, pandas) │      │   (Anthropic SDK)    │
│   - Ticker input    │      │                      │      │                      │
│   - KPI cards       │      │   - 30D OHLCV        │      │   - Strict system    │
│   - Plotly chart    │ ◀─── │   - SMA20 overlay    │      │     prompt           │
│   - Markdown panel  │      │   - News headlines   │      │   - Markdown out     │
│   - Headline feed   │      │   - Price metrics    │      │                      │
└─────────────────────┘      └──────────┬───────────┘      └──────────┬───────────┘
                                        │                              │
                                        ▼                              ▼
                              ┌──────────────────────┐     ┌──────────────────────┐
                              │  core/chart_builder  │     │      Claude API      │
                              │  (Plotly Figure)     │     │   (claude-opus-4-7)  │
                              └──────────────────────┘     └──────────────────────┘
```

### Why this architecture matters

The interesting engineering pattern here is the **fusion of structured and unstructured data into a single LLM context window**:

| Source                | Type           | Role                                                                       |
| --------------------- | -------------- | -------------------------------------------------------------------------- |
| `yfinance` OHLCV      | Structured     | Authoritative price action — hard numbers Claude is forbidden to invent.   |
| `yfinance` news feed  | Unstructured   | Sentiment signal — headlines that contextualize *why* the price moved.     |
| `PriceMetrics` object | Pre-aggregated | Compact, prompt-friendly summary (last close, %Δ, 30D high/low, SMA trend).|

This is a lightweight RAG pattern: rather than retrieving from a vector store, we retrieve from live financial APIs *at request time*, then hand the merged context to the model with a strict system prompt that bans hallucinated fundamentals.

---

## 🧰 Tech Stack

| Layer            | Tool             | Why                                                                |
| ---------------- | ---------------- | ------------------------------------------------------------------ |
| UI               | `streamlit`      | Zero-boilerplate dashboard with built-in caching and layout tools. |
| Market data      | `yfinance`       | Free, reliable Yahoo Finance wrapper; ships price + news in one library. |
| Data wrangling   | `pandas`         | OHLCV time-series manipulation and SMA calculation.                |
| Visualization    | `plotly`         | Production-grade interactive candlesticks with shared-x volume panel. |
| LLM orchestration| `anthropic`      | Official Claude SDK; we call `claude-opus-4-7` with a strict system prompt. |
| Secrets          | `python-dotenv`  | Local `.env` loading for the Anthropic API key.                    |

---

## 🚀 Quickstart

### 1. Clone & install

```bash
git clone <your-fork-url> auto-quant-briefing
cd auto-quant-briefing
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure your API key

```bash
cp .env.example .env
# then edit .env and paste your Anthropic API key
```

### 3. Run the app

```bash
streamlit run app.py
```

The dashboard opens at <http://localhost:8501>.

---

## 🔍 Usage Examples

| Ticker     | What it represents                        | Why it's a good demo                                  |
| ---------- | ----------------------------------------- | ----------------------------------------------------- |
| `SPY`      | **S&P 500** ETF (broad U.S. equities)     | Dense news flow, smooth candles — clean baseline.     |
| `QQQ`      | **NASDAQ-100** ETF (U.S. tech-heavy)      | Rich tech-earnings headlines, higher volatility.      |
| `BTC-USD`  | **Bitcoin** spot price                    | 24/7 candles, crypto-specific sentiment headlines.    |
| `NVDA`     | NVIDIA (single-stock, AI bellwether)      | Earnings-driven gaps; tests Claude's risk framing.    |
| `AAPL`     | Apple                                     | Mature single-stock with consistent news coverage.    |

Try toggling between `SPY` and `BTC-USD` to see how the briefing's tone and risk callouts shift between a regulated index ETF and a 24/7 crypto asset.

---

## 🗂️ Project Layout

```
auto-quant-briefing/
├── app.py                  # Streamlit entrypoint — UI, layout, glue
├── core/
│   ├── __init__.py
│   ├── data_fetcher.py     # yfinance OHLCV + news + PriceMetrics
│   ├── chart_builder.py    # Plotly candlestick + volume figure
│   └── llm_analyst.py      # Claude system prompt + briefing call
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 🧠 LLM Prompt Design

The system prompt in `core/llm_analyst.py` is intentionally conservative:

- **No fabricated fundamentals.** Claude is told it has no access to earnings, ratios, or analyst targets and must not invent them.
- **No buy/sell calls.** The output is framed as risks and opportunities only.
- **Strict markdown schema.** Three H3 sections in fixed order, 2–3 single-sentence bullets each.
- **Empty-news handling.** If `yfinance` returns no headlines, Claude must say so explicitly under *Key Market Sentiment* rather than fabricating sentiment.

This pattern — *use the LLM as a structured-output formatter, not a fact source* — is the same one that makes RAG pipelines reliable in production.

---

## 🛡️ Disclaimers

This project is a **portfolio / educational** demonstration of data engineering and LLM orchestration. Nothing here constitutes investment advice. Market data is sourced from Yahoo Finance via `yfinance` and is provided as-is. Always verify before acting on any output.

---

## 📜 License

MIT — see `LICENSE` (add your own when forking).
