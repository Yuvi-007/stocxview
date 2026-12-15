# StocXView — Frozen Data & API Contracts (v1.3)

> **Rule #0:** Tech Lead owns `contracts/`. Read-only for all other roles. All timestamps in Kafka, Spark, MinIO, PostgreSQL, and FastAPI MUST be **UTC ISO-8601** (e.g., `2026-12-04T04:45:00Z`). Convert to **IST (`Asia/Kolkata`)** strictly in React.

## 1. Kafka Topics (Apache Kafka 3.9.2 KRaft)

### `stock-prices` (Partition Key: `ticker`)

```json
{
  "ticker": "RELIANCE.NS",
  "price": 2945.2,
  "volume": 120400,
  "timestamp": "2026-12-04T04:45:00Z"
}
```

### `market-news` (Partition Key: `url_hash` = SHA-256 hex of `url`)

```json
{
  "url_hash": "a9f3c2e1b8...",
  "headline": "Jio announces new 5G enterprise cloud partnership",
  "source": "Economic Times",
  "url": "https://economictimes.indiatimes.com/markets/stocks/news/sample-headline",
  "published_at": "2026-12-04T04:45:00Z"
}
```

- **Alias Precedence:** Match aliases longest-string-first (case-insensitive) so `"Kotak Mahindra"` resolves to `KOTAKBANK.NS` before `"Mahindra"` matches `M&M.NS`.

### `market-news-dlq` (Dead Letter Queue)

```json
{
  "raw_payload": "<original broken string>",
  "error_reason": "JSON_PARSE_ERROR | MISSING_TIMESTAMP | SCHEMA_MISMATCH",
  "failed_at": "2026-12-04T04:45:05Z"
}
```

## 2. MinIO Lake Buckets

- `bronze-raw/` — Raw Kafka JSON archives + `dlq/` quarantine records
- `silver-parquet/` — Cleaned Parquet partitioned by `year=YYYY/month=MM/day=DD/`
- `spark-checkpoints/` — Isolated per-query checkpoint directories (`s3a://spark-checkpoints/{query_name}/`)

## 3. PostgreSQL 16 Serving Tables

- `stock_prices (id, ticker, price, volume, timestamp)` — `UNIQUE (ticker, timestamp)` | `INDEX idx_prices_ticker_ts (ticker, timestamp DESC)`
- `news_events (url_hash, ticker, headline, source, url, sentiment_score, sentiment_label, published_at)` — `PK (url_hash)` | `INDEX idx_news_ticker_ts (ticker, published_at DESC)`
- `sentiment_rollups (ticker, window_start, window_end, avg_sentiment, article_count)` — `PK (ticker, window_start)`
- `daily_summaries (ticker, summary_date, open_price, close_price, price_change_pct, avg_sentiment, article_count)` — `PK (ticker, summary_date)`

**VADER Thresholds:** `>= 0.05` -> `POSITIVE` | `<= -0.05` -> `NEGATIVE` | else -> `NEUTRAL`.

## 4. FastAPI Endpoints (Port `8000`)

CORS allows `http://localhost:5173` and `http://127.0.0.1:5173`. All timestamps are UTC ISO-8601.

1. `GET /api/status`
   `{ "mode": "REPLAY", "status": "healthy", "active_tickers": 20, "news_count_today": 12, "last_updated_at": "2026-12-04T04:45:00Z" }`
2. `GET /api/tickers`
   `[{ "ticker", "price", "change_pct", "volume", "avg_sentiment", "sentiment_label", "article_count", "updated_at" }]`
   - `change_pct = ((latest_price - day_open_price) / day_open_price) * 100` (`0.0` if only 1 tick exists).
   - `sentiment_label` derived from `avg_sentiment` using VADER thresholds (`>= 0.05` `POSITIVE`, `<= -0.05` `NEGATIVE`, else `NEUTRAL`).
3. `GET /api/company/{ticker}/chart?range=1H|3H|1D` (default `1D`)
   `{ "ticker": "RELIANCE.NS", "prices": [{"ts", "price", "volume"}], "sentiment": [{"window_start", "avg_sentiment", "article_count"}] }`
4. `GET /api/news/feed?ticker=&sentiment=&limit=50`
   `[{ "url_hash", "ticker", "headline", "source", "url", "sentiment_score", "sentiment_label", "published_at" }]`
   - When `ticker` is empty, include both Nifty 20 and `MARKET_GENERAL` headlines.
5. `GET /api/summaries/daily`
   `[{ "ticker", "summary_date", "price_change_pct", "avg_sentiment", "article_count" }]`

## 5. Additive UI Fields (v1.3)

The backend returns these extra fields alongside the frozen shapes above. They are additive only: every field listed in Section 4 keeps its name, type, and meaning, so older clients can ignore them.

| Endpoint | Extra field | Type | Meaning |
| --- | --- | --- | --- |
| `GET /api/status` | `counts` | object | Row totals: `{ "stock_prices", "news_events", "sentiment_rollups", "daily_summaries" }` (integers) |
| `GET /api/tickers` | `tick_count` | integer | Price ticks stored for the ticker on the UTC day of its latest tick (`change_pct` is `0.0` when this is `1`) |
| `GET /api/summaries/daily` | `open_price` | number or null | First price of the UTC day, `NUMERIC(12,2)` |
| `GET /api/summaries/daily` | `close_price` | number or null | Last price of the UTC day, `NUMERIC(12,2)` |
