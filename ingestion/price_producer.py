import logging
import os
import time

import pandas as pd
import yfinance as yf

from kafka_client import (
    PRICES_TOPIC,
    build_producer,
    get_bootstrap_servers,
    load_tickers,
    price_message,
    utc_now_iso,
)

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

NIFTY20_TICKERS = load_tickers()


def fetch_batched_prices(tickers: list[str]) -> list[dict]:
    """Download the latest 1-minute bar for all tickers in one batched call."""
    data = yf.download(
        tickers=tickers,
        period="1d",
        interval="1m",
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        threads=False,
    )
    if data is None or data.empty:
        return []

    records: list[dict] = []
    for ticker in tickers:
        if ticker not in data.columns.get_level_values(0):
            continue
        frame = data[ticker].dropna(subset=["Close"])
        if frame.empty:
            continue
        bar_time = frame.index[-1]
        last = frame.iloc[-1]
        volume = last.get("Volume", 0)
        records.append(
            price_message(
                ticker,
                float(last["Close"]),
                0 if pd.isna(volume) else int(volume),
                pd.Timestamp(bar_time).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
        )
    return records


def run_price_producer() -> None:
    mode = os.getenv("MODE", "LIVE").strip().upper()
    if mode != "LIVE":
        print(f"MODE is '{mode}'. Set MODE=LIVE in .env to run price_producer.py.")
        return

    poll_sec = float(os.getenv("PRICE_POLL_INTERVAL_SEC", "60"))
    run_once = os.getenv("RUN_ONCE", "false").strip().lower() in ("1", "true", "yes")
    producer = build_producer()
    print(f"Starting MODE=LIVE price_producer -> brokers={get_bootstrap_servers()}, topic={PRICES_TOPIC}")

    try:
        while True:
            rows = fetch_batched_prices(NIFTY20_TICKERS)
            for message in rows:
                producer.send(PRICES_TOPIC, key=message["ticker"], value=message)
            producer.flush()
            print(f"[{utc_now_iso()}] Published {len(rows)}/{len(NIFTY20_TICKERS)} price ticks to '{PRICES_TOPIC}'.")
            if run_once:
                break
            time.sleep(poll_sec)
    finally:
        producer.close()


if __name__ == "__main__":
    run_price_producer()
