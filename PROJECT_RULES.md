STOCXVIEW - MASTER TECHNICAL SPEC & TEAM POLICY

Project: StocXView — Real-Time Indian Stock & News Sentiment Dashboard
Duration: 5-Day Sprint | Team Size: 6 Members
Rule #0: This document is the Single Source of Truth (mirrored in
the repo root as PROJECT_RULES.md and CLAUDE.md). Any change
to schemas, ports, tickers, or API routes requires a GitHub
Issue approved by the Tech Lead BEFORE anyone edits code.

---

1. PINNED TECH VERSIONS & VERIFIED DOCKER IMAGES (MATCH EXACTLY)

---

- Local Python (Host/Backend): 3.11.x
- Apache Kafka (KRaft): apache/kafka:3.9.2 (NO Zookeeper, NO bitnami/kafka)
- Kafka UI: ghcr.io/kafbat/kafka-ui:latest (active fork of provectus)
- Apache Spark: apache/spark:3.5.4-python3
  (custom spark/Dockerfile uses USER root -> pip install
  vaderSentiment psycopg2-binary -> USER spark)
- PostgreSQL: postgres:16-alpine
- MinIO (Local S3 Lake): pgsty/minio:RELEASE.2026-08-04T00-00-00Z
  (full Web Console; local stocxview-net dev only)
- Apache Airflow: apache/airflow:2.10.2-python3.11
  (custom storage/airflow/Dockerfile adds pyarrow s3fs psycopg2-binary)
- Backend: FastAPI + Uvicorn + psycopg2-binary / SQLAlchemy
- Frontend: Node.js 20 LTS + React + Vite + Tailwind CSS + Recharts/Tremor
- IDE & VCS: VS Code + Git Bash (LF \n) + Docker Desktop

---

2. TEAM ROLES, FOLDER BOUNDARIES, SHARED FILES & GIT BRANCHES

---

Strict Rule: Edit files ONLY inside YOUR assigned folder.

- Tech Lead (Infra/PRs): Folders: infra/, contracts/, scripts/, docs/, root configs | Branch: feat/infra (manages main & dev)
- Teammate 1 (Ingestion): Folder: ingestion/ | Branch: feat/ingestion
- Teammate 2 (Stream/Spark): Folder: spark/ | Branch: feat/spark-stream
- Teammate 3 (Storage/DAGs): Folder: storage/ (storage/sql/, storage/airflow/dags/) | Branch: feat/storage-airflow
- Teammate 4 (Backend API): Folder: backend/ | Branch: feat/backend-api
- Teammate 5 (Frontend UI): Folder: frontend/ | Branch: feat/frontend-ui

Locked Shared File Paths (Tech Lead owns contracts/ & scripts/; read-only for others):

- contracts/aliases.json (Nifty 20 ticker + alias lookup dictionary)
- contracts/seed_data.sql (50 sample rows for Day-1 Backend/Frontend dev)
- contracts/schemas.md (Frozen JSON & SQL contracts)
- ingestion/replay_data/nifty20_prices.csv
- ingestion/replay_data/market_news.jsonl
- scripts/reset_demo.sh (10-second clean demo reset script)

---

3. LOCKED NIFTY 20 TICKER LIST & ALIAS RULES

---

Exact 20 NSE tickers (Yahoo Finance format — exact spelling required):

1.  RELIANCE.NS 2. TCS.NS 3. HDFCBANK.NS 4. ICICIBANK.NS
2.  INFY.NS 6. BHARTIARTL.NS 7. SBIN.NS 8. ITC.NS
3.  LT.NS 10. HINDUNILVR.NS 11. BAJFINANCE.NS 12. AXISBANK.NS
4.  KOTAKBANK.NS 14. MARUTI.NS 15. SUNPHARMA.NS 16. HCLTECH.NS
5.  TITAN.NS 18. NTPC.NS 19. M&M.NS 20. WIPRO.NS

Alias mapping examples (full dictionary lives in contracts/aliases.json):

- "Jio", "RIL", "Ambani", "Reliance" -> RELIANCE.NS
- "Infy", "Infosys" -> INFY.NS
- "Airtel", "Bharti" -> BHARTIARTL.NS
- "SBI", "State Bank" -> SBIN.NS
- "BFL", "Bajaj Finance" -> BAJFINANCE.NS
- "HUL", "Hindustan Unilever" -> HINDUNILVR.NS
- "L&T", "Larsen" -> LT.NS
- "Mahindra", "M&M" -> M&M.NS
  Unmatched general market headlines -> tag as ticker = "MARKET_GENERAL".

---

4. DOCKER NETWORK, PORTS & LAPTOP RAM PROFILES

---

Shared Docker Bridge Network: stocxview-net
Rule: Inside Docker containers use service names; from VS Code/browser use localhost.

- Kafka (KRaft): Container: kafka:9092 | Host (VS Code): localhost:29092
- Kafka UI: Host Browser: localhost:8080
- MinIO API/UI: Container: minio:9000 | Host API: localhost:9000 | Console: localhost:9001
- PostgreSQL 16: Container: postgres:5432 | Host (VS Code): localhost:5432
- Spark Job UI: Host Browser: localhost:4040 (active while job runs)
- Airflow Web: Host Browser: localhost:8085 (avoids port 8080 Kafka UI clash)
- FastAPI: Host Browser: localhost:8000 (Swagger docs: /docs)
- React (Vite): Host Browser: localhost:5173

Compose Profiles (protects laptop RAM — default daily stack is `core` only):

- core: postgres + minio + kafka + kafka-ui
- stream: adds spark + producers
- batch: adds airflow (run ONLY when developing/testing EOD batch DAGs)

---

5. LOCKED KAFKA TOPICS & UTC JSON CONTRACTS

---

All timestamps MUST be UTC ISO-8601 (e.g., "2026-12-02T04:45:00Z").

Topic 1: stock-prices (Partition Key: ticker)
{
"ticker": "RELIANCE.NS",
"price": 2945.20,
"volume": 120400,
"timestamp": "2026-12-02T04:45:00Z"
}

Topic 2: market-news (Partition Key: url_hash = SHA-256 hex of url)
{
"url_hash": "a9f3c2e1b8...",
"headline": "Jio announces new 5G enterprise cloud partnership",
"source": "Economic Times",
"url": "https://economictimes.indiatimes.com/...",
"published_at": "2026-12-02T04:45:00Z"
}

Topic 3: market-news-dlq (Dead Letter Queue)
{
"raw_payload": "<original broken string>",
"error_reason": "JSON_PARSE_ERROR | MISSING_TIMESTAMP | SCHEMA_MISMATCH",
"failed_at": "2026-12-02T04:45:05Z"
}

---

6. INGESTION MODES (.env -> MODE=LIVE | REPLAY)

---

- MODE=LIVE:
  - price_producer.py uses a SINGLE batched yf.download(TICKERS, period="1d", interval="1m")
    call every 60s (never 20 individual yf.Ticker().info calls — prevents Yahoo 429 bans).
  - news_producer.py polls RSS feeds (Economic Times, Livemint, Moneycontrol,
    Google News RSS) via feedparser every 60-120s with an in-memory seen-URL set.
- MODE=REPLAY:
  - Uses ONE shared chronological replay_runner.py reading both
    ingestion/replay_data/nifty20_prices.csv and market_news.jsonl on a SINGLE synced clock
    at 5x-10x speed (controlled by REPLAY_SPEED_SEC in .env), preventing price/news drift.
  - Shifts all replay timestamps forward by the SAME offset to current UTC so prices,
    news, and 15-min rolling windows align cleanly on the dashboard.
- Normalization at Producer: strip HTML tags, compute SHA-256 url_hash,
  convert ALL dates to strict UTC ISO-8601 before publishing to Kafka.

---

7. PYSPARK STREAMING & CONNECTOR RULES (10-SECOND MICRO-BATCHES)

---

Required Spark 3.5.4 (Scala 2.12) Connectors & MinIO S3A Config:

- Kafka: org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.4
- MinIO S3A: org.apache.hadoop:hadoop-aws:3.3.4
  com.amazonaws:aws-java-sdk-bundle:1.12.262 (MANDATORY — prevents ClassNotFoundException)
- S3A Conf: fs.s3a.endpoint=http://minio:9000 | fs.s3a.path.style.access=true | fs.s3a.connection.ssl.enabled=false
- Python Deps: Built into spark/Dockerfile using USER root -> pip install --no-cache-dir
  vaderSentiment psycopg2-binary -> USER spark (compatible with Spark's Python 3.8 image).

Processing Order & Output Modes:

1. Validate JSON via from_json; route null/malformed/missing-timestamp records to market-news-dlq
   and archive raw bad payloads to MinIO bronze-raw/dlq/.
2. Deduplicate news with 10-minute watermark on published_at + dropDuplicates(["url_hash"]).
3. Map headline text to Nifty 20 ticker via broadcast contracts/aliases.json.
4. Score sentiment using VADER compound score (-1.0 to +1.0):
   > = 0.05 -> "POSITIVE" | <= -0.05 -> "NEGATIVE" | else -> "NEUTRAL".
5. Compute 15-minute sliding windows every 5 minutes per ticker:
   window(col("published_at"), "15 minutes", "5 minutes")
   using outputMode("update") -> foreachBatch -> Postgres ON CONFLICT (ticker, window_start) DO UPDATE
   (prevents 25-minute watermark blank-chart delay during live demos).
6. Checkpointing: EVERY streaming query MUST use its own isolated MinIO path:
   s3a://spark-checkpoints/{query_name}/ (never share one checkpoint folder).

---

8. DUAL STORAGE CONTRACTS (MINIO + POSTGRESQL + AIRFLOW)

---

MinIO Buckets (Cold Lake — Permanent):

- bronze-raw/ (raw events & DLQ quarantine JSON)
- silver-parquet/ (cleaned Parquet partitioned by year=YYYY/month=MM/day=DD/)
- spark-checkpoints/ (isolated per-query Spark offsets/state)

PostgreSQL Tables (Hot Serving DB — 7 to 14 days retention):
All Spark writes use foreachBatch with idempotent ON CONFLICT upserts.

Table 1: stock_prices

- id BIGSERIAL PRIMARY KEY
- ticker VARCHAR(20) NOT NULL
- price NUMERIC(12,2) NOT NULL
- volume BIGINT NOT NULL
- timestamp TIMESTAMPTZ NOT NULL
- UNIQUE (ticker, timestamp) | INDEX idx_prices_ticker_ts (ticker, timestamp DESC)

Table 2: news_events

- url_hash VARCHAR(64) PRIMARY KEY
- ticker VARCHAR(20) NOT NULL
- headline TEXT NOT NULL
- source VARCHAR(100) NOT NULL
- url TEXT NOT NULL
- sentiment_score DOUBLE PRECISION NOT NULL
- sentiment_label VARCHAR(16) NOT NULL
- published_at TIMESTAMPTZ NOT NULL
- INDEX idx_news_ticker_ts (ticker, published_at DESC)

Table 3: sentiment_rollups

- ticker VARCHAR(20) NOT NULL
- window_start TIMESTAMPTZ NOT NULL
- window_end TIMESTAMPTZ NOT NULL
- avg_sentiment DOUBLE PRECISION NOT NULL
- article_count INT NOT NULL
- PRIMARY KEY (ticker, window_start)

Table 4: daily_summaries (Written by Airflow at 10:30 UTC / 4:00 PM IST Mon-Fri)

- ticker VARCHAR(20) NOT NULL
- summary_date DATE NOT NULL
- open_price NUMERIC(12,2)
- close_price NUMERIC(12,2)
- price_change_pct DOUBLE PRECISION
- avg_sentiment DOUBLE PRECISION
- article_count INT
- PRIMARY KEY (ticker, summary_date)

Airflow DAG Rules (DAG ID: stocxview_eod_summary | Cron: 30 10 \* \* 1-5 UTC = 4:00 PM IST):

- Task 1: Read day's Parquet from MinIO (via pyarrow/s3fs) -> compute daily_summaries -> upsert Postgres.
- Task 2: Delete rows older than 14 days from stock_prices, news_events, sentiment_rollups.
- Demo Trigger: Must support on-demand manual runs (`airflow dags trigger stocxview_eod_summary`
  or Airflow UI Play button) so evaluators see EOD summaries populate live at any time of day.

---

9. LOCKED FASTAPI ENDPOINTS, CALCULATIONS & FRONTEND RULES

---

CORS: Must allow http://localhost:5173 and http://127.0.0.1:5173.
All API responses return UTC ISO-8601 timestamps.

- GET /api/status
  -> { "mode": "REPLAY", "status": "healthy", "active_tickers": 20, "news_count_today": 42, "last_updated_at": "2026-12-02T04:45:00Z" }
- GET /api/tickers
  -> [{ "ticker", "price", "change_pct", "volume", "avg_sentiment", "sentiment_label", "article_count", "updated_at" }]
  - Calculation rules:
    - change_pct = ((latest_price - day_open_price) / day_open_price) \* 100 (0.0 if only 1 tick exists).
    - sentiment_label derived from avg_sentiment using VADER thresholds (>=0.05 POSITIVE, <=-0.05 NEGATIVE, else NEUTRAL).
- GET /api/company/{ticker}/chart?range=1H|3H|1D (default: 1D)
  -> { "ticker", "prices": [{"ts", "price", "volume"}], "sentiment": [{"window_start", "avg_sentiment", "article_count"}] }
- GET /api/news/feed?ticker=&sentiment=&limit=50
  -> [{ "url_hash", "ticker", "headline", "source", "url", "sentiment_score", "sentiment_label", "published_at" }]
  - When ticker is empty, include both Nifty 20 and "MARKET_GENERAL" headlines.
- GET /api/summaries/daily
  -> [{ "ticker", "summary_date", "price_change_pct", "avg_sentiment", "article_count" }]

Frontend UI Rules (React + Tailwind, built with Claude Code using this exact spec):

- Poll FastAPI every 5-10s (no mandatory WebSockets in v1).
- Convert UTC -> IST (Asia/Kolkata) strictly in the React client.
- 5 Core UI Components: (1) Top Status & Ticker Bar with LIVE/REPLAY badge,
  (2) Alias-Aware Nifty 20 Sentiment Watchlist, (3) Dual-Axis Price vs. 15m Sentiment Chart,
  (4) Filterable News Feed with source/IST time/sentiment pill, (5) Airflow EOD Insights Strip.

---

10. 5-DAY SPRINT EXECUTION PLAN & MANDATORY MERGE GATES

---

- Phase 0 (Day 1 AM): Repo setup, branch protection, Kanban board, Docker sanity check, 5 practice README PRs.
  - Gate 0: All 6 laptops clone, run `docker compose --profile core up -d` (Postgres healthy), and merge practice PR.
- Phase 1 (Day 1 PM): Lock `contracts/`, sample `replay_data/`, full `core` Docker stack, SQL DDL, mock API & UI scaffold.
  - Gate 1: `core` profile boots healthy; all 5 mock FastAPI routes return valid JSON.
- Phase 2 (Day 2): Parallel component build on individual `feat/*` branches against locked contracts.
  - Gate 2: Every module passes local standalone verification on its own branch.
- Phase 3 (Day 3): Full end-to-end streaming integration (Producer -> Kafka -> Spark -> MinIO/Postgres -> FastAPI -> React).
  - Gate 3: 1 Replay Mode event flows from CSV/JSONL to live React chart in IST.
- Phase 4 (Day 4): DLQ routing, MinIO checkpoints, Airflow 4 PM IST DAG, and 4 Mandatory Chaos Drills:
  (1) Kill & restart Spark mid-stream -> verify 0 duplicate rows in Postgres.
  (2) Inject malformed JSON into `market-news` -> verify stream survives & record lands in `market-news-dlq`.
  (3) Send 5 duplicate headlines -> verify watermark dedupe keeps only 1 row.
  (4) Monitor Docker Desktop RAM -> confirm laptop stays responsive with profiles.
  - Gate 4: All 4 chaos drills pass + Airflow EOD summary renders on UI.
- Phase 5 (Day 5): Code freeze, `scripts/reset_demo.sh` (10s clean reset), merge `dev` -> `main`, tag `v1.0.0`, 5-min demo rehearsal.
  - Gate 5: Clean 10-second reset + flawless end-to-end demo from `main`.

---

11. TEAM OPERATING WORKFLOW, DO'S & DON'TS

---

Workflow Rules:

- Kanban Board (GitHub Projects): Backlog -> Ready -> In Progress -> In Review -> Done.
- Issue Labels: phase-0..5 | infra, ingestion, spark, storage, backend, frontend | blocker (red).
- Daily 10-Min Standup: (1) Finished yesterday, (2) Doing today, (3) Any blocker.
- 20-Minute Blocker Rule: Stuck > 20 mins -> apply `blocker` label / ping Discord / start VS Code Live Share with Tech Lead.
- PR Policy: Small PRs only, targeting `dev`, linked via `Closes #<id>`, 1 Tech Lead approval required.

DO:

- DO convert all timestamps to UTC at ingestion and to IST (Asia/Kolkata) ONLY in React.
- DO load all secrets, ports, and MODE flags from `.env` (never hardcode).
- DO sync `dev` into your personal `feat/*` branch every morning before coding.
- DO use Conventional Commits: `feat(scope):`, `fix(scope):`, `docs(scope):`, `chore(scope):`.
- DO clone to a clean local path (e.g., `C:\Projects\stocxview`) with LF (`\n`) line endings.

DON'T:

- DON'T push directly to `main` or `dev`, and NEVER run `git push --force`.
- DON'T edit files outside your folder or alter `.vscode/`, `docker-compose.yml`, or `contracts/` without Tech Lead approval.
- DON'T commit `.env`, secrets, `node_modules/`, `.venv/`, `__pycache__/`, or `.parquet` files.
- DON'T clone inside OneDrive/Google Drive folders (breaks Docker volume mounts on Windows).
- DON'T hardcode `localhost` inside Dockerized Python code (use `kafka`, `postgres`, `minio`).
- DON'T pull deprecated `bitnami/kafka` or `minio/minio:latest`; never add Zookeeper, Redis, MongoDB, or FinBERT/LLMs in v1.
- DON'T scrape NSE/BSE sites directly as primary feeds (Akamai anti-bot blocks them).
- DON'T add out-of-scope v2 features (login/auth, price prediction ML, paid APIs, live trading).
