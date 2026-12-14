from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from airflow import DAG
from airflow.operators.python import PythonOperator

DAGS_DIR = Path(__file__).resolve().parent
if str(DAGS_DIR) not in sys.path:
    sys.path.insert(0, str(DAGS_DIR))

from eod_tasks import run_eod_batch  # noqa: E402


def _execute_eod_batch(**context) -> dict:
    """Run the EOD summary upsert and 14-day retention cleanup using .env settings."""
    _ = context
    summary = run_eod_batch(bucket="silver-parquet", retention_days=14)
    print("stocxview_eod_summary result:", summary)
    return summary


default_args = {
    "owner": "atharvj104",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="stocxview_eod_summary",
    description="Daily EOD summary upsert from MinIO silver-parquet and 14-day retention cleanup (UTC)",
    default_args=default_args,
    start_date=datetime(2026, 12, 1, tzinfo=timezone.utc),
    schedule="30 10 * * 1-5",
    catchup=False,
    max_active_runs=1,
    tags=["stocxview", "storage", "eod", "utc"],
) as dag:
    run_eod_task = PythonOperator(
        task_id="run_eod_summary_and_cleanup",
        python_callable=_execute_eod_batch,
    )