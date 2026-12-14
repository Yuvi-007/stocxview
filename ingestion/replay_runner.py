import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup
from dotenv import load_dotenv
from kafka import KafkaProducer

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
load_dotenv(REPO_ROOT / ".env")


def utc_now_iso() -> str:
    """Return current time formatted as UTC ISO-8601 ending with 'Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def strip_html(raw_text: str) -> str:
    """Remove HTML tags and decode HTML entities into clean plain text."""
    if not raw_text:
        return ""
    soup = BeautifulSoup(raw_text, "html.parser")
    return " ".join(soup.get_text().split())


def compute_url_hash(url: str) -> str:
    """Return a deterministic SHA-256 hex digest for a news URL."""
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()


def build_producer(bootstrap_servers: str) -> KafkaProducer:
    """Create a KafkaProducer that serializes keys and values as UTF-8 strings."""
    return KafkaProducer(
        bootstrap_servers=[
            s.strip() for s in bootstrap_servers.split(",") if s.strip()
        ],
        key_serializer=lambda k: k.encode("utf-8") if k is not None else None,
        value_serializer=lambda v: v.encode("utf-8"),
    )


def load_price_rows(csv_path: Path) -> list[dict]:
    """Load stock price rows from CSV."""
    rows: list[dict] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                {
                    "ticker": row["ticker"].strip(),
                    "source_timestamp": row["timestamp"].strip(),
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": int(float(row["volume"])),
                }
            )
    return rows


def load_news_lines(jsonl_path: Path) -> list[tuple[int, str]]:
    """Load raw lines (with 1-based line numbers) from JSONL."""
    lines: list[tuple[int, str]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for idx, raw_line in enumerate(f, start=1):
            stripped = raw_line.strip()
            if stripped:
                lines.append((idx, stripped))
    return lines


def run_replay() -> None:
    """Replay CSV prices and JSONL news on a synchronized clock."""
    mode = os.getenv("MODE", "REPLAY").strip().upper()
    if mode != "REPLAY":
        print(f"MODE is '{mode}'. Set MODE=REPLAY in .env to run replay_runner.py.")
        return

    bootstrap_servers = os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        os.getenv("KAFKA_HOST_BOOTSTRAP", "localhost:29092"),
    )
    prices_topic = os.getenv("KAFKA_PRICES_TOPIC", "stock-prices")
    news_topic = os.getenv("KAFKA_NEWS_TOPIC", "market-news")
    dlq_topic = os.getenv("KAFKA_NEWS_DLQ_TOPIC", "market-news-dlq")
    replay_speed_sec = float(os.getenv("REPLAY_SPEED_SEC", "0.2"))

    prices_csv = BASE_DIR / "replay_data" / "nifty20_prices.csv"
    news_jsonl = BASE_DIR / "replay_data" / "market_news.jsonl"

    price_rows = load_price_rows(prices_csv)
    news_lines = load_news_lines(news_jsonl)

    producer = build_producer(bootstrap_servers)
    total_steps = max(len(price_rows), len(news_lines))

    print(
        f"Starting MODE=REPLAY -> brokers={bootstrap_servers}, "
        f"speed={replay_speed_sec}s/step, steps={total_steps}"
    )

    prices_sent = 0
    news_sent = 0
    dlq_sent = 0

    try:
        for step in range(total_steps):
            # 1. Emit price record if available at this clock tick
            if step < len(price_rows):
                p = price_rows[step]
                price_payload = {
                    "ticker": p["ticker"],
                    "timestamp": utc_now_iso(),
                    "open": p["open"],
                    "high": p["high"],
                    "low": p["low"],
                    "close": p["close"],
                    "volume": p["volume"],
                    "mode": "REPLAY",
                }
                producer.send(
                    prices_topic,
                    key=p["ticker"],
                    value=json.dumps(price_payload),
                )
                prices_sent += 1

            # 2. Emit news record or route malformed JSON to DLQ
            if step < len(news_lines):
                line_num, raw_line = news_lines[step]
                try:
                    record = json.loads(raw_line)
                    url = str(record.get("url", "")).strip()
                    title_clean = strip_html(str(record.get("title", "")))
                    url_hash = compute_url_hash(url)

                    news_payload = {
                        "url_hash": url_hash,
                        "url": url,
                        "title": title_clean,
                        "source": str(record.get("source", "")).strip(),
                        "published_at": utc_now_iso(),
                        "mode": "REPLAY",
                    }
                    producer.send(
                        news_topic,
                        key=url_hash,
                        value=json.dumps(news_payload),
                    )
                    news_sent += 1
                except json.JSONDecodeError as exc:
                    dlq_payload = {
                        "line_number": line_num,
                        "error": str(exc),
                        "raw_record": raw_line,
                        "ingested_at": utc_now_iso(),
                        "mode": "REPLAY",
                    }
                    producer.send(
                        dlq_topic,
                        key=f"line-{line_num}",
                        value=json.dumps(dlq_payload),
                    )
                    dlq_sent += 1

            if replay_speed_sec > 0:
                time.sleep(replay_speed_sec)

        producer.flush()
    finally:
        producer.close()

    print(
        f"Replay complete -> {prices_topic}: {prices_sent}, "
        f"{news_topic}: {news_sent}, {dlq_topic}: {dlq_sent}"
    )


if __name__ == "__main__":
    run_replay()
