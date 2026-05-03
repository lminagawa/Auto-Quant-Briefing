"""Claude-powered briefing generator.

Combines structured price metrics with unstructured news headlines and asks
Claude to emit a strict, markdown-formatted analyst briefing. The system
prompt is intentionally conservative — Claude is instructed to refuse to
fabricate fundamentals and to flag low-signal cases.
"""
from __future__ import annotations

import os
from typing import List

from anthropic import Anthropic

from .data_fetcher import PriceMetrics

DEFAULT_MODEL = "claude-opus-4-7"

SYSTEM_PROMPT = """You are a disciplined quantitative analyst writing a daily
desk briefing for a buy-side trader. Your output must be concise, neutral,
and grounded strictly in the data provided. You do not have access to
fundamentals, earnings transcripts, or macroeconomic data beyond the headlines
and price metrics included in the user message.

Hard rules:
- Never invent prices, ratios, earnings figures, or analyst targets.
- If the news sample is empty or off-topic, explicitly say so under "Key Market Sentiment".
- Treat the price metrics as authoritative; treat headlines as sentiment signal only.
- Keep each bullet to a single sentence. No hedging filler ("it is important to note...").
- Do not give buy/sell recommendations. Frame everything as risks and opportunities.

Output must be valid GitHub-flavored markdown with exactly these three H3 sections,
in this order:

### Key Market Sentiment
- 2 to 3 bullets summarizing the tone of the headlines and how it aligns (or
  conflicts) with the recent price action.

### Downside Risks
- 2 to 3 bullets describing concrete bearish catalysts or technical weaknesses
  visible in the data.

### Upside Opportunities
- 2 to 3 bullets describing concrete bullish catalysts or technical strengths
  visible in the data.
"""


def _format_headlines(headlines: List[dict]) -> str:
    if not headlines:
        return "(no recent headlines returned by the data feed)"
    lines = []
    for i, h in enumerate(headlines, start=1):
        published = f" — {h['published']}" if h.get("published") else ""
        lines.append(f"{i}. {h['title']} ({h['publisher']}{published})")
    return "\n".join(lines)


def generate_briefing(
    metrics: PriceMetrics,
    headlines: List[dict],
    *,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
) -> str:
    """Call Claude and return the markdown briefing string.

    Raises `RuntimeError` if no API key is configured so the Streamlit layer
    can surface a clear remediation message.
    """
    key = api_key or os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Add it to your .env file or environment."
        )

    user_message = (
        "Please produce the structured briefing for the following ticker.\n\n"
        "## Price Metrics (last 30 trading days)\n"
        f"{metrics.as_prompt_block()}\n\n"
        "## Recent News Headlines\n"
        f"{_format_headlines(headlines)}\n"
    )

    client = Anthropic(api_key=key)
    response = client.messages.create(
        model=model,
        max_tokens=900,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    parts = [block.text for block in response.content if getattr(block, "type", None) == "text"]
    return "\n".join(parts).strip() or "_Claude returned an empty response._"
