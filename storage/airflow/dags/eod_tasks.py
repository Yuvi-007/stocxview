import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg2
import pyarrow as pa
import pyarrow.parquet as pq
import s3fs


def load_dotenv_if_present(env_path: str = ".env") -> None:
    """Load simple KEY=VALUE lines from .env without overriding already-set env vars."""
    path = Path(env_path)
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_pg_connection():
    """Create a PostgreSQL connection using environment variables from .env."""
    load_dotenv_if_present()
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = int(os.getenv("POSTGRES_PORT", "5432"))
    dbname = os.getenv("POSTGRES_DB", "stocxview")
    user = os.getenv("POSTGRES_USER", "stocx_admin")
    password = os.getenv("POSTGRES_PASSWORD", "")

    return psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
    )


def get_s3_filesystem() -> s3fs.S3FileSystem:
    """Create an S3FileSystem client pointed at MinIO using .env settings."""
    load_dotenv_if_present()
    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    access_key = os.getenv("MINIO_ROOT_USER") or os.getenv("MINIO_ACCESS_KEY", "")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD") or os.getenv("MINIO_SECRET_KEY", "")

    use_ssl = endpoint.lower().startswith("https://")
    clean_endpoint = endpoint.replace("https://", "").replace("http://", "").rstrip("/")

    return s3fs.S3FileSystem(
        key=access_key,
        secret=secret_key,
        client_kwargs={"endpoint_url": f"{'https' if use_ssl else 'http'}://{clean_endpoint}"},
        use_ssl=use_ssl,
    )


def read_silver_parquet(bucket: str = "silver-parquet") -> pa.Table:
    """Read all Parquet files under MinIO bucket silver-parquet into a PyArrow Table."""
    fs = get_s3_filesystem()
    pattern = f"{bucket}/**/*.parquet"
    parquet_files = fs.glob(pattern)
    if not parquet_files:
        # Also check top-level parquet files directly in the bucket
        direct_files = [p for p in fs.ls(bucket, detail=False) if p.endswith(".parquet")]
        parquet_files = direct_files

    if not parquet_files:
        return pa.table({})

    tables = []
    for file_path in parquet_files:
        with fs.open(file_path, "rb") as f:
            tables.append(pq.read_table(f))

    return pa.concat_tables(tables, promote_options="default") if tables else pa.table({})


def _to_utc_datetime(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)
    dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_daily_summaries(table: pa.Table, target_date_utc=None) -> list[dict]:
    """
    Compute open_price, close_price, price_change_pct, avg_sentiment, and article_count
    per symbol for target_date_utc (defaults to today's UTC date).
    """
    if table.num_rows == 0:
        return []

    if target_date_utc is None:
        target_date_utc = datetime.now(timezone.utc).date()

    rows = table.to_pylist()
    grouped: dict[str, list[dict]] = {}

    for r in rows:
        symbol = r.get("symbol")
        if not symbol:
            continue

        ts_raw = r.get("event_time") or r.get("timestamp") or r.get("ts")
        dt_utc = _to_utc_datetime(ts_raw)
        if dt_utc is not None and dt_utc.date() != target_date_utc:
            continue

        grouped.setdefault(str(symbol), []).append((dt_utc, r))

    summaries: list[dict] = []
    for symbol, items in grouped.items():
        # Sort chronologically in UTC so first = open, last = close
        items.sort(key=lambda pair: pair[0] or datetime.min.replace(tzinfo=timezone.utc))

        prices = [
            float(item["price"])
            for _, item in items
            if item.get("price") is not None
        ]
        if not prices:
            continue

        open_price = round(prices[0], 4)
        close_price = round(prices[-1], 4)
        if open_price != 0:
            price_change_pct = round(((close_price - open_price) / open_price) * 100.0, 4)
        else:
            price_change_pct = 0.0

        sentiments = [
            float(item["sentiment_score"])
            for _, item in items
            if item.get("sentiment_score") is not None
        ]
        avg_sentiment = round(sum(sentiments) / len(sentiments), 6) if sentiments else 0.0

        article_count = sum(
            int(item.get("article_count") or 0)
            for _, item in items
        )

        summaries.append(
            {
                "symbol": symbol,
                "summary_date": target_date_utc,
                "open_price": open_price,
                "close_price": close_price,
                "price_change_pct": price_change_pct,
                "avg_sentiment": avg_sentiment,
                "article_count": article_count,
            }
        )

    return summaries


def upsert_daily_summaries(summaries: list[dict]) -> int:
    """Upsert computed daily summaries into PostgreSQL table daily_summaries."""
    if not summaries:
        return 0

    sql = """
    INSERT INTO daily_summaries (
        symbol,
        summary_date,
        open_price,
        close_price,
        price_change_pct,
        avg_sentiment,
        article_count,
        updated_at
    )
    VALUES (
        %(symbol)s,
        %(summary_date)s,
        %(open_price)s,
        %(close_price)s,
        %(price_change_pct)s,
        %(avg_sentiment)s,
        %(article_count)s,
        (NOW() AT TIME ZONE 'UTC')
    )
    ON CONFLICT (symbol, summary_date)
    DO UPDATE SET
        open_price = EXCLUDED.open_price,
        close_price = EXCLUDED.close_price,
        price_change_pct = EXCLUDED.price_change_pct,
        avg_sentiment = EXCLUDED.avg_sentiment,
        article_count = EXCLUDED.article_count,
        updated_at = (NOW() AT TIME ZONE 'UTC');
    """

    conn = get_pg_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.executemany(sql, summaries)
        return len(summaries)
    finally:
        conn.close()


def cleanup_old_records(retention_days: int = 14) -> dict[str, int]:
    """Delete rows older than retention_days (in UTC) from stock_prices, news_events, and sentiment_rollups."""
    cutoff_utc = datetime.now(timezone.utc) - timedelta(days=retention_days)

    queries = {
        "stock_prices": (
            "DELETE FROM stock_prices WHERE event_time < %s;",
            (cutoff_utc,),
        ),
        "news_events": (
            "DELETE FROM news_events WHERE published_at < %s;",
            (cutoff_utc,),
        ),
        "sentiment_rollups": (
            "DELETE FROM sentiment_rollups WHERE window_end < %s;",
            (cutoff_utc,),
        ),
    }

    deleted_counts: dict[str, int] = {}
    conn = get_pg_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                for table_name, (sql, params) in queries.items():
                    cur.execute(sql, params)
                    deleted_counts[table_name] = cur.rowcount
        return deleted_counts
    finally:
        conn.close()


def run_eod_batch(bucket: str = "silver-parquet", retention_days: int = 14) -> dict:
    """Run full EOD summary upsert + 14-day retention cleanup."""
    now_utc = datetime.now(timezone.utc)
    parquet_table = read_silver_parquet(bucket=bucket)
    summaries = compute_daily_summaries(parquet_table, target_date_utc=now_utc.date())
    upserted = upsert_daily_summaries(summaries)
    deleted = cleanup_old_records(retention_days=retention_days)

    return {
        "run_at_utc": now_utc.isoformat(),
        "upserted_daily_summaries": upserted,
        "deleted_rows": deleted,
    }


if __name__ == "__main__":
    result = run_eod_batch()
    print("EOD batch completed:", result)