import hashlib
import json
import os
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, MarkupResemblesLocatorWarning
from dotenv import load_dotenv
from kafka import KafkaProducer

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
load_dotenv(REPO_ROOT / ".env")
warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)

PRICES_TOPIC = os.getenv("KAFKA_PRICES_TOPIC", "stock-prices")
NEWS_TOPIC = os.getenv("KAFKA_NEWS_TOPIC", "market-news")
DLQ_TOPIC = os.getenv("KAFKA_NEWS_DLQ_TOPIC", "market-news-dlq")


def running_in_docker() -> bool:
    return Path("/.dockerenv").exists()


def get_bootstrap_servers() -> str:
    """Use kafka:9092 inside Docker and localhost:<KAFKA_HOST_PORT> on the host."""
    if running_in_docker():
        return os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    host_override = os.getenv("KAFKA_HOST_BOOTSTRAP")
    if host_override:
        return host_override
    return f"localhost:{os.getenv('KAFKA_HOST_PORT', '29092')}"


def load_tickers() -> list[str]:
    with (REPO_ROOT / "contracts" / "aliases.json").open(encoding="utf-8") as f:
        return json.load(f)["tickers"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def strip_html(raw_text: str) -> str:
    if not raw_text:
        return ""
    return " ".join(BeautifulSoup(raw_text, "html.parser").get_text().split())


def compute_url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()


def build_producer() -> KafkaProducer:
    servers = [s.strip() for s in get_bootstrap_servers().split(",") if s.strip()]
    return KafkaProducer(
        bootstrap_servers=servers,
        acks="all",
        key_serializer=lambda k: k.encode("utf-8"),
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
    )


def price_message(ticker: str, price: float, volume: int, timestamp: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "price": round(float(price), 2),
        "volume": int(volume),
        "timestamp": timestamp,
    }


def news_message(url: str, headline: str, source: str, published_at: str) -> dict[str, Any]:
    return {
        "url_hash": compute_url_hash(url),
        "headline": strip_html(headline),
        "source": strip_html(source),
        "url": url.strip(),
        "published_at": published_at,
    }


def dlq_message(raw_payload: str, error_reason: str) -> dict[str, Any]:
    return {
        "raw_payload": raw_payload,
        "error_reason": error_reason,
        "failed_at": utc_now_iso(),
    }
