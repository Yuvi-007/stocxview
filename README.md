# StocXView — Real-Time Indian Stock & News Sentiment Dashboard

A 6-person, 5-day Big Data streaming pipeline tracking the **Nifty 20** (Apache Kafka KRaft, PySpark Structured Streaming, MinIO, PostgreSQL, Apache Airflow, FastAPI, and React).

- **Single Source of Truth:** Read `PROJECT_RULES.md` before writing code.
- **Quick Start:** Copy `.env.example` to `.env` and run `docker compose --profile core up -d`.

## Run the Full Pipeline

All commands run in PowerShell from `D:\stocxview` (the repo root) unless a step says otherwise. Passwords, ports and `MODE` come from `.env`.

### One-time setup

```powershell
Copy-Item .env.example .env        # then fill in the passwords in .env

python -m venv ingestion\.venv; ingestion\.venv\Scripts\pip install -r ingestion\requirements.txt
py -3.12 -m venv storage\.venv;  storage\.venv\Scripts\pip install -r storage\requirements.txt
python -m venv backend\.venv;    backend\.venv\Scripts\pip install -r backend\requirements.txt
cd frontend; npm install; cd ..
```

### Every run

1. **Check port 8000 is free.** If another app or container already uses it, stop that first, or use port 8001 (see below).

   ```powershell
   docker ps --format "{{.Names}} {{.Ports}}" | Select-String 8000
   ```

2. **Start Kafka, PostgreSQL, MinIO, Kafka UI and Spark.**

   ```powershell
   docker compose --profile core --profile stream up -d --wait
   ```

3. **Reset the demo data** so the news and mood charts refill (about 20 s, ends with 40 / 12 / 10 / 5). The reset stops Spark, so start it again afterwards.

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1
   docker compose --profile core --profile stream up -d spark
   ```

4. **Replay prices and news** (about 1 minute, ends with `stock-prices: 24, market-news: 33, market-news-dlq: 1`). Then wait about 30 s for Spark to write.

   ```powershell
   ingestion\.venv\Scripts\python.exe ingestion\main.py
   ```

5. **Run the end-of-day batch.** It should print `upserted_daily_summaries: 20`.

   ```powershell
   storage\.venv\Scripts\python.exe storage\airflow\dags\eod_tasks.py
   ```

6. **Start the API** in a new terminal and leave it running. Check http://localhost:8000/api/status shows `"status":"healthy"`.

   ```powershell
   cd D:\stocxview\backend
   .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

7. **Start the website** in another new terminal and leave it running, then open http://localhost:5173 and hard-refresh (Ctrl+Shift+R).

   ```powershell
   cd D:\stocxview\frontend
   npm run dev
   ```

**If port 8000 must stay in use**, start the API with `--port 8001` in step 6, and start the website with:

```powershell
$env:VITE_API_BASE_URL = 'http://localhost:8001'; npm run dev
```

### Useful pages

| What | URL |
| --- | --- |
| Dashboard | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| Kafka UI | http://localhost:8080 |
| MinIO console | http://localhost:9001 |
| Spark UI (while Spark runs) | http://localhost:4040 |

### Shut down

Press Ctrl+C in the API and website terminals, then:

```powershell
docker compose --profile stream stop spark                     # frees the most RAM
docker compose --profile core --profile batch stop airflow     # only if you started it
docker compose --profile core --profile stream down            # stop everything, keep the data
```

### Troubleshooting

- **Blank page, or `React is not defined` in the browser console:** the dev server started without its config. Stop it (Ctrl+C) and run `npm run dev` again from inside `frontend\`.
- **"Not connected" banner, or the API returns 404:** the StocXView API is not running, or another app holds port 8000. Check with the command in step 1.
- **News does not change after a replay:** the same headlines were already processed, so Spark drops them as duplicates. Run the reset in step 3 first.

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
