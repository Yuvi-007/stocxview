import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf
from dotenv import load_dotenv
from kafka import KafkaProducer

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
load_dotenv(REPO_ROOT / ".env")

NIFTY20_TICKERS = [
    "RELIANCE.NS",
    "TCS.NS",
    "HDFCBANK.NS",
    "INFY.NS",
    "ICICIBANK.NS",
    "HINDUNILVR.NS",
    "ITC.NS",
    "SBIN.NS",
    "BHARTIARTL.NS",
    "KOTAKBANK.NS",
    "LT.NS",
    "AXISBANK.NS",
    "ASIANPAINT.NS",
    "MARUTI.NS",
    "SUNPHARMA.NS",
    "TITAN.NS",
    "BAJFINANCE.NS",
    "M&M.NS",
    "POWERGRID.NS",
    "NTPC.NS",
]


def utc_now_iso() -> str:
    """Return current time formatted as UTC ISO-8601 ending with 'Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_producer(bootstrap_servers: str) -> KafkaProducer:
    """Create a KafkaProducer that serializes keys and values as UTF-8 strings."""
    return KafkaProducer(
        bootstrap_servers=[
            s.strip() for s in bootstrap_servers.split(",") if s.strip()
        ],
        key_serializer=lambda k: k.encode("utf-8") if k is not None else None,
        value_serializer=lambda v: v.encode("utf-8"),
    )


def fetch_batched_prices(
    tickers: list[str], period: str = "1d", interval: str = "1m"
) -> list[dict]:
    """Download latest OHLCV rows for all tickers in a single batched call."""
    data = yf.download(
        tickers=tickers,
        period=period,
        interval=interval,
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        threads=False,
    )
    if data is None or data.empty:
        data = yf.download(
            tickers=tickers,
            period="5d",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=False,
        )
    if data is None or data.empty:
        return []

    records: list[dict] = []
    is_multi = isinstance(data.columns, pd.MultiIndex)

    for ticker in tickers:
        try:
            df_t = (
                data[ticker].dropna(how="all")
                if is_multi and ticker in data.columns.get_level_values(0)
                else data.dropna(how="all")
            )
            if df_t.empty:
                continue
            last_row = df_t.iloc[-1]

            open_val = last_row.get("Open")
            high_val = last_row.get("High")
            low_val = last_row.get("Low")
            close_val = last_row.get("Close")
            vol_val = last_row.get("Volume", 0)

            if (
                pd.isna(open_val)
                or pd.isna(high_val)
                or pd.isna(low_val)
                or pd.isna(close_val)
            ):
                continue

            records.append(
                {
                    "ticker": ticker,
                    "timestamp": utc_now_iso(),
                    "open": float(open_val),
                    "high": float(high_val),
                    "low": float(low_val),
                    "close": float(close_val),
                    "volume": int(float(vol_val)) if not pd.isna(vol_val) else 0,
                    "mode": "LIVE",
                }
            )
        except Exception as exc:
            print(f"Skipping {ticker} due to parse error: {exc}")

    return records


def run_price_producer() -> None:
    """Publish live batched Nifty 20 stock prices to Kafka."""
    mode = os.getenv("MODE", "LIVE").strip().upper()
    if mode != "LIVE":
        print(f"MODE is '{mode}'. Set MODE=LIVE in .env to run price_producer.py.")
        return

    bootstrap_servers = os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        os.getenv("KAFKA_HOST_BOOTSTRAP", "localhost:29092"),
    )
    prices_topic = os.getenv("KAFKA_PRICES_TOPIC", "stock-prices")
    poll_sec = float(os.getenv("PRICE_POLL_INTERVAL_SEC", "60"))
    run_once = os.getenv("RUN_ONCE", "false").strip().lower() in ("1", "true", "yes")

    producer = build_producer(bootstrap_servers)
    print(
        f"Starting MODE=LIVE price_producer -> brokers={bootstrap_servers}, "
        f"topic={prices_topic}, run_once={run_once}"
    )

    try:
        while True:
            rows = fetch_batched_prices(NIFTY20_TICKERS)
            for payload in rows:
                producer.send(
                    prices_topic,
                    key=payload["ticker"],
                    value=json.dumps(payload),
                )
            producer.flush()
            print(
                f"[{utc_now_iso()}] Published {len(rows)}/{len(NIFTY20_TICKERS)} "
                f"live Nifty 20 price ticks to '{prices_topic}'."
            )

            if run_once:
                break
            time.sleep(poll_sec)
    finally:
        producer.close()


if __name__ == "__main__":
    run_price_producer()
