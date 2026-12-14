from __future__ import annotations

import os
from typing import Tuple

from dotenv import load_dotenv

load_dotenv()

POSITIVE_WORDS = {
    "surge",
    "surges",
    "gain",
    "gains",
    "bullish",
    "rally",
    "rallies",
    "profit",
    "profits",
    "growth",
    "beat",
    "beats",
    "up",
    "high",
    "strong",
}

NEGATIVE_WORDS = {
    "drop",
    "drops",
    "fall",
    "falls",
    "bearish",
    "loss",
    "losses",
    "slump",
    "crash",
    "down",
    "low",
    "weak",
    "miss",
    "misses",
    "risk",
}


def get_sentiment_mode() -> str:
    """Read sentiment scoring mode from .env (defaults to keyword)."""
    return os.getenv("SENTIMENT_MODE", "keyword").strip().lower()


def score_headline(text: str | None) -> Tuple[float, str]:
    """Return (score, label) where score is in [-1.0, 1.0] and label is positive/negative/neutral."""
    _ = get_sentiment_mode()
    if not text:
        return 0.0, "neutral"

    tokens = [
        token.strip(".,!?;:\"'()[]{}@#$%^&*-_=+/\\|<>").lower()
        for token in text.split()
    ]
    tokens = [t for t in tokens if t]

    if not tokens:
        return 0.0, "neutral"

    pos_count = sum(1 for t in tokens if t in POSITIVE_WORDS)
    neg_count = sum(1 for t in tokens if t in NEGATIVE_WORDS)
    total = pos_count + neg_count

    if total == 0:
        return 0.0, "neutral"

    score = round((pos_count - neg_count) / total, 4)
    if score > 0.15:
        label = "positive"
    elif score < -0.15:
        label = "negative"
    else:
        label = "neutral"

    return score, label