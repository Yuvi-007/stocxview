import json
import os
import time
from calendar import timegm
from datetime import datetime, timezone

import feedparser

from kafka_client import (
    DLQ_TOPIC,
    NEWS_TOPIC,
    build_producer,
    compute_url_hash,
    dlq_message,
    get_bootstrap_servers,
    news_message,
    strip_html,
    utc_now_iso,
)

DEFAULT_RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://www.livemint.com/rss/markets",
    "https://news.google.com/rss/search?q=Nifty+OR+Sensex&hl=en-IN&gl=IN&ceid=IN:en",
]


def entry_published_utc(entry: dict) -> str | None:
    parsed_time = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed_time:
        return None
    return datetime.fromtimestamp(timegm(parsed_time), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_feed_urls() -> list[str]:
    raw = os.getenv("RSS_FEEDS", "").strip()
    if raw:
        return [u.strip() for u in raw.split(",") if u.strip()]
    return DEFAULT_RSS_FEEDS


def run_news_producer() -> None:
    mode = os.getenv("MODE", "LIVE").strip().upper()
    if mode != "LIVE":
        print(f"MODE is '{mode}'. Set MODE=LIVE in .env to run news_producer.py.")
        return

    poll_sec = float(os.getenv("NEWS_POLL_INTERVAL_SEC", "90"))
    run_once = os.getenv("RUN_ONCE", "false").strip().lower() in ("1", "true", "yes")
    feeds = get_feed_urls()
    producer = build_producer()
    seen_hashes: set[str] = set()
    print(f"Starting MODE=LIVE news_producer -> brokers={get_bootstrap_servers()}, feeds={len(feeds)}")

    try:
        while True:
            news_sent = 0
            dlq_sent = 0
            for feed_url in feeds:
                parsed = feedparser.parse(feed_url)
                source_name = strip_html(parsed.feed.get("title", "")) or feed_url

                for entry in parsed.entries:
                    url = str(entry.get("link", "")).strip()
                    title = strip_html(str(entry.get("title", "")))
                    published_at = entry_published_utc(entry)
                    reason = None
                    if not url or not title:
                        reason = "SCHEMA_MISMATCH"
                    elif published_at is None:
                        reason = "MISSING_TIMESTAMP"
                    if reason:
                        raw = json.dumps({"title": entry.get("title"), "link": entry.get("link")}, default=str)
                        producer.send(DLQ_TOPIC, key=compute_url_hash(feed_url + raw), value=dlq_message(raw, reason))
                        dlq_sent += 1
                        continue

                    publisher = strip_html(str(entry.get("source", {}).get("title", "")))
                    message = news_message(url, title, publisher or source_name, published_at)
                    if message["url_hash"] in seen_hashes:
                        continue
                    seen_hashes.add(message["url_hash"])
                    producer.send(NEWS_TOPIC, key=message["url_hash"], value=message)
                    news_sent += 1

            producer.flush()
            print(f"[{utc_now_iso()}] News poll -> {NEWS_TOPIC}: {news_sent}, {DLQ_TOPIC}: {dlq_sent}")
            if run_once:
                break
            time.sleep(poll_sec)
    finally:
        producer.close()


if __name__ == "__main__":
    run_news_producer()
