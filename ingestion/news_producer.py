import hashlib
import json
import os
import time
from calendar import timegm
from datetime import datetime, timezone
from pathlib import Path

import feedparser
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from kafka import KafkaProducer

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
load_dotenv(REPO_ROOT / ".env")

DEFAULT_RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://www.livemint.com/rss/markets",
]


def utc_now_iso() -> str:
    """Return current time formatted as UTC ISO-8601 ending with 'Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def entry_published_utc(entry: dict) -> str:
    """Convert feedparser published_parsed/updated_parsed struct_time to UTC ISO-8601."""
    parsed_time = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed_time:
        ts = timegm(parsed_time)
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    return utc_now_iso()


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


def get_feed_urls() -> list[str]:
    """Read comma-separated RSS_FEEDS from .env or fall back to Indian market feeds."""
    raw = os.getenv("RSS_FEEDS", "").strip()
    if raw:
        return [u.strip() for u in raw.split(",") if u.strip()]
    return DEFAULT_RSS_FEEDS


def run_news_producer() -> None:
    """Poll RSS feeds and publish normalized market news to Kafka."""
    mode = os.getenv("MODE", "LIVE").strip().upper()
    if mode != "LIVE":
        print(f"MODE is '{mode}'. Set MODE=LIVE in .env to run news_producer.py.")
        return

    bootstrap_servers = os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        os.getenv("KAFKA_HOST_BOOTSTRAP", "localhost:29092"),
    )
    news_topic = os.getenv("KAFKA_NEWS_TOPIC", "market-news")
    dlq_topic = os.getenv("KAFKA_NEWS_DLQ_TOPIC", "market-news-dlq")
    poll_sec = float(os.getenv("NEWS_POLL_INTERVAL_SEC", "120"))
    run_once = os.getenv("RUN_ONCE", "false").strip().lower() in ("1", "true", "yes")
    feeds = get_feed_urls()

    producer = build_producer(bootstrap_servers)
    seen_hashes: set[str] = set()

    print(
        f"Starting MODE=LIVE news_producer -> brokers={bootstrap_servers}, "
        f"topic={news_topic}, feeds={len(feeds)}, run_once={run_once}"
    )

    try:
        while True:
            news_sent = 0
            dlq_sent = 0

            for feed_url in feeds:
                parsed = feedparser.parse(feed_url)
                source_name = strip_html(parsed.feed.get("title", feed_url)) or feed_url

                if parsed.get("bozo") and not parsed.entries:
                    dlq_payload = {
                        "feed_url": feed_url,
                        "error": str(
                            parsed.get("bozo_exception", "Malformed RSS feed")
                        ),
                        "raw_record": feed_url,
                        "ingested_at": utc_now_iso(),
                        "mode": "LIVE",
                    }
                    producer.send(
                        dlq_topic,
                        key=compute_url_hash(feed_url),
                        value=json.dumps(dlq_payload),
                    )
                    dlq_sent += 1
                    continue

                for entry in parsed.entries:
                    url = str(entry.get("link", "")).strip()
                    title_clean = strip_html(str(entry.get("title", "")))

                    if not url or not title_clean:
                        dlq_payload = {
                            "feed_url": feed_url,
                            "error": "Missing required url or title in RSS entry",
                            "raw_record": json.dumps(
                                {
                                    "title": entry.get("title"),
                                    "link": entry.get("link"),
                                },
                                default=str,
                            ),
                            "ingested_at": utc_now_iso(),
                            "mode": "LIVE",
                        }
                        producer.send(
                            dlq_topic,
                            key=compute_url_hash(feed_url + title_clean),
                            value=json.dumps(dlq_payload),
                        )
                        dlq_sent += 1
                        continue

                    url_hash = compute_url_hash(url)
                    if url_hash in seen_hashes:
                        continue
                    seen_hashes.add(url_hash)

                    news_payload = {
                        "url_hash": url_hash,
                        "url": url,
                        "title": title_clean,
                        "source": source_name,
                        "published_at": entry_published_utc(entry),
                        "mode": "LIVE",
                    }
                    producer.send(
                        news_topic,
                        key=url_hash,
                        value=json.dumps(news_payload),
                    )
                    news_sent += 1

            producer.flush()
            print(
                f"[{utc_now_iso()}] News poll complete -> "
                f"{news_topic}: {news_sent}, {dlq_topic}: {dlq_sent}"
            )

            if run_once:
                break
            time.sleep(poll_sec)
    finally:
        producer.close()


if __name__ == "__main__":
    run_news_producer()
