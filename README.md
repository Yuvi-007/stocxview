# StocXView — Real-Time Indian Stock & News Sentiment Dashboard

A 6-person, 5-day Big Data streaming pipeline tracking the **Nifty 20** (Apache Kafka KRaft, PySpark Structured Streaming, MinIO, PostgreSQL, Apache Airflow, FastAPI, and React).

- **Single Source of Truth:** Read `PROJECT_RULES.md` before writing code.
- **Quick Start:** Copy `.env.example` to `.env` and run `docker compose --profile core up -d`.

## Run the Full Pipeline

All commands run from the repo root in PowerShell. Passwords, ports and `MODE` come from `.env`. Each Python folder (`ingestion`, `storage`, `backend`) uses its own `.venv` with `pip install -r requirements.txt`.

```powershell
# 1. Start Kafka, PostgreSQL, MinIO, Kafka UI and the Spark streaming job
docker compose --profile core --profile stream up -d

# 2. Replay prices and news into Kafka (MODE=REPLAY in .env)
ingestion\.venv\Scripts\python.exe ingestion\main.py

# 3. Run the end-of-day batch from the host (fills daily_summaries)
storage\.venv\Scripts\python.exe storage\airflow\dags\eod_tasks.py

# 4. Start FastAPI on http://localhost:8000 (Swagger at /docs)
cd backend; .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

# 5. In a new terminal, start React on http://localhost:5173
cd frontend; npm install; npm run dev

# 6. Stop Spark when you are done streaming, to save RAM
docker compose --profile stream stop spark
```

## Reset the Demo

Stops Spark, empties the `bronze-raw`, `silver-parquet` and `spark-checkpoints` buckets (the buckets stay), recreates the three Kafka topics, and re-seeds PostgreSQL from `contracts/seed_data.sql`. It finishes by checking the row counts (40 / 12 / 10 / 5). Safe to run repeatedly, and it takes about 20 s.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1   # Windows
bash scripts/reset_demo.sh                                         # Git Bash, macOS, Linux
```

Then restart streaming with step 1 above and replay again.

## Live Mode

Set `MODE=LIVE` in `.env` and run `ingestion\.venv\Scripts\python.exe ingestion\main.py`. Prices come from one batched `yf.download` call every 60 s (`PRICE_POLL_INTERVAL_SEC`), and headlines come from Economic Times, Moneycontrol, Livemint and Google News RSS every 90 s (`NEWS_POLL_INTERVAL_SEC`, or a comma-separated `RSS_FEEDS`). To test a single cycle without editing `.env`:

```powershell
$env:MODE = 'LIVE'; $env:RUN_ONCE = 'true'
ingestion\.venv\Scripts\python.exe ingestion\price_producer.py
ingestion\.venv\Scripts\python.exe ingestion\news_producer.py
Remove-Item Env:MODE, Env:RUN_ONCE
```

Live and replay data share the same topics, so run the demo reset before switching back to `MODE=REPLAY`.

## Optional Airflow (batch profile)

Airflow is not started by default. To run the `stocxview_eod_summary` DAG in the Airflow UI at http://localhost:8085:

```powershell
docker compose --profile core --profile batch up -d --build airflow
docker compose --profile core --profile batch exec airflow cat standalone_admin_password.txt   # password for user admin
docker compose --profile core --profile batch stop airflow
```

![StocXView pipeline](docs/stocxview-pipeline.png)

For the full architecture, code tour and rebuild steps, see the [StocXView Complete Project Guide](docs/StocXView_Complete_Project_Guide.pdf).
