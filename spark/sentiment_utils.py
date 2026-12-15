from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Optional

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


@lru_cache(maxsize=1)
def _analyzer() -> SentimentIntensityAnalyzer:
    return SentimentIntensityAnalyzer()


def sentiment_label(score: float) -> str:
    if score >= 0.05:
        return "POSITIVE"
    if score <= -0.05:
        return "NEGATIVE"
    return "NEUTRAL"


def score_headline(text: Optional[str]) -> float:
    """Return the VADER compound score in [-1.0, 1.0]."""
    if not text:
        return 0.0
    return float(_analyzer().polarity_scores(text)["compound"])


def load_alias_patterns(aliases_path: str) -> tuple[list[tuple[str, str]], str]:
    """Return (alias, ticker) pairs sorted longest alias first, plus the default ticker."""
    with open(aliases_path, encoding="utf-8") as f:
        data = json.load(f)
    pairs = [
        (alias, ticker)
        for ticker, aliases in data["aliases"].items()
        for alias in aliases
    ]
    pairs.sort(key=lambda pair: len(pair[0]), reverse=True)
    return pairs, data.get("default_ticker", "MARKET_GENERAL")


@lru_cache(maxsize=4096)
def _alias_regex(alias: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", re.IGNORECASE)


def match_ticker(headline: Optional[str], pairs: list[tuple[str, str]], default_ticker: str) -> str:
    if not headline:
        return default_ticker
    for alias, ticker in pairs:
        if _alias_regex(alias).search(headline):
            return ticker
    return default_ticker
