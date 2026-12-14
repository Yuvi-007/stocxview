# StocXView ingestion

The ingestion service publishes the locked Kafka JSON contracts.

## Setup

Python 3.11 is required.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r ingestion\requirement.txt
```

Start the core stack before running producers:

```powershell
docker compose --profile core up -d
```

Host processes should use `localhost:29092` as the Kafka bootstrap address:

```powershell
$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"
```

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
