import csv
import json
import os
import time
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path

from kafka_client import (
    DLQ_TOPIC,
    NEWS_TOPIC,
    PRICES_TOPIC,
    build_producer,
    dlq_message,
    get_bootstrap_servers,
    load_tickers,
    news_message,
    price_message,
)
from time_utils import parse_utc

BASE_DIR = Path(__file__).resolve().parent
PRICES_CSV = BASE_DIR / "replay_data" / "nifty20_prices.csv"
NEWS_JSONL = BASE_DIR / "replay_data" / "market_news.jsonl"


def to_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_price_events(tickers: set[str]) -> tuple[list[tuple], int]:
    """Return (source_time, 'price', row) events for locked Nifty 20 tickers only."""
    events: list[tuple] = []
    skipped = 0
    with PRICES_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ticker = row["ticker"].strip()
            if ticker not in tickers:
                skipped += 1
                continue
            events.append((parse_utc(row["timestamp"]), "price", row))
    return events, skipped


def load_news_events() -> list[tuple]:
    """Return (source_time, kind, payload) events; broken lines keep their file position."""
    events: list[tuple] = []
    last_time = None
    with NEWS_JSONL.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                events.append((last_time, "dlq", (line, "JSON_PARSE_ERROR")))
                continue
            if not isinstance(record, dict) or not record.get("url") or not record.get("title"):
                events.append((last_time, "dlq", (line, "SCHEMA_MISMATCH")))
                continue
            if not record.get("published_at"):
                events.append((last_time, "dlq", (line, "MISSING_TIMESTAMP")))
                continue
            last_time = parse_utc(record["published_at"])
            events.append((last_time, "news", record))
    return events


def run_replay() -> None:
    mode = os.getenv("MODE", "REPLAY").strip().upper()
    if mode != "REPLAY":
        print(f"MODE is '{mode}'. Set MODE=REPLAY in .env to run replay_runner.py.")
        return

    speed_sec = float(os.getenv("REPLAY_SPEED_SEC", "2.0"))
    price_events, skipped = load_price_events(set(load_tickers()))
    news_events = load_news_events()

    first_time = min(e[0] for e in price_events + news_events if e[0] is not None)
    events = [(e[0] or first_time, i, e[1], e[2]) for i, e in enumerate(price_events + news_events)]
    events.sort(key=lambda e: (e[0], e[1]))

    offset = datetime.now(timezone.utc).replace(microsecond=0) - events[-1][0]
    steps = [list(group) for _, group in groupby(events, key=lambda e: e[0])]

    print(
        f"Starting MODE=REPLAY -> brokers={get_bootstrap_servers()}, "
        f"speed={speed_sec}s/step, steps={len(steps)}, skipped_non_nifty20_prices={skipped}"
    )

    producer = build_producer()
    sent = {PRICES_TOPIC: 0, NEWS_TOPIC: 0, DLQ_TOPIC: 0}
    try:
        for index, step in enumerate(steps):
            for source_time, _, kind, payload in step:
                shifted = to_iso(source_time + offset)
                if kind == "price":
                    message = price_message(
                        payload["ticker"].strip(),
                        float(payload["close"]),
                        int(float(payload["volume"])),
                        shifted,
                    )
                    producer.send(PRICES_TOPIC, key=message["ticker"], value=message)
                    sent[PRICES_TOPIC] += 1
                elif kind == "news":
                    message = news_message(
                        str(payload["url"]),
                        str(payload["title"]),
                        str(payload.get("source", "")),
                        shifted,
                    )
                    producer.send(NEWS_TOPIC, key=message["url_hash"], value=message)
                    sent[NEWS_TOPIC] += 1
                else:
                    raw_line, reason = payload
                    message = dlq_message(raw_line, reason)
                    producer.send(DLQ_TOPIC, key=reason, value=message)
                    sent[DLQ_TOPIC] += 1
            producer.flush()
            if speed_sec > 0 and index < len(steps) - 1:
                time.sleep(speed_sec)
    finally:
        producer.close()

    print("Replay complete -> " + ", ".join(f"{topic}: {count}" for topic, count in sent.items()))


if __name__ == "__main__":
    run_replay()
