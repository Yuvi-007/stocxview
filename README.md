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

![StocXView pipeline](docs/stocxview-pipeline.png)

For the full architecture, code tour and rebuild steps, see the [StocXView Complete Project Guide](docs/StocXView_Complete_Project_Guide.pdf).
