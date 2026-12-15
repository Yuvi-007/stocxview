# StocXView ingestion

The ingestion service publishes the locked Kafka JSON contracts.

## Setup

Python 3.11 or 3.12 is supported (kafka-python 2.3.3).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r ingestion\requirements.txt
```

Start the core stack before running producers:

```powershell
docker compose --profile core up -d
```

Host processes connect to `localhost:${KAFKA_HOST_PORT}` automatically; inside Docker the producers use `KAFKA_BOOTSTRAP_SERVERS` (`kafka:9092`). Set `KAFKA_HOST_BOOTSTRAP` to override the host address.

## Live mode

Run the stock and news producers in separate terminals:

```powershell
python ingestion\price_producer.py
python ingestion\news_producer.py
```

The price producer makes one batched `yf.download(...)` call for all 20 tickers every 60 seconds. The news producer polls the configured RSS feeds every 90 seconds and de-duplicates URLs in memory.

## Replay mode

Place Tech Lead-approved replay files at:

- `ingestion/replay_data/nifty20_prices.csv`
- `ingestion/replay_data/market_news.jsonl`

Run:

```powershell
$env:MODE="REPLAY"
$env:REPLAY_SPEED_SEC="2.0"
python ingestion\replay_runner.py
```

The replay runner merges both inputs by source timestamp, shifts every timestamp by the same offset to the current UTC time, and publishes stock/news events on one chronological clock.
