import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg2
import pyarrow.parquet as pq
import s3fs
from psycopg2.extras import execute_values

ENV_CANDIDATES = [Path.cwd() / ".env", Path(__file__).resolve().parents[3] / ".env"]


def load_dotenv_if_present() -> None:
    """Load KEY=VALUE lines from the repo .env without overriding variables that are already set."""
    for path in ENV_CANDIDATES:
        if not path.exists():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return


def get_pg_connection():
    load_dotenv_if_present()
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "stocxview"),
        user=os.getenv("POSTGRES_USER", "stocx_admin"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        options="-c timezone=UTC",
    )


def get_s3_filesystem() -> s3fs.S3FileSystem:
    load_dotenv_if_present()
    default_endpoint = f"http://localhost:{os.getenv('MINIO_API_PORT', '9000')}"
    return s3fs.S3FileSystem(
        key=os.getenv("MINIO_ROOT_USER", ""),
        secret=os.getenv("MINIO_ROOT_PASSWORD", ""),
        client_kwargs={"endpoint_url": os.getenv("MINIO_ENDPOINT", default_endpoint)},
    )


def read_day(fs: s3fs.S3FileSystem, bucket: str, dataset: str, day: date) -> list[dict]:
    """Read one UTC day partition of a silver Parquet dataset."""
    prefix = f"{bucket}/{dataset}/year={day:%Y}/month={day:%m}/day={day:%d}"
    rows: list[dict] = []
    for file_path in fs.glob(f"{prefix}/*.parquet"):
        with fs.open(file_path, "rb") as f:
            rows.extend(pq.read_table(f).to_pylist())
    return rows


def compute_daily_summaries(prices: list[dict], news: list[dict], day: date) -> list[dict]:
    """Open/close from the first/last tick of the day; sentiment from unique headlines."""
    ticks: dict[str, list[tuple]] = {}
    for r in prices:
        ticks.setdefault(r["ticker"], []).append((r["timestamp"], float(r["price"])))

    headlines: dict[str, dict[str, float]] = {}
    for r in news:
        headlines.setdefault(r["ticker"], {})[r["url_hash"]] = float(r["sentiment_score"])

    summaries = []
    for ticker, series in ticks.items():
        series.sort()
        open_price = round(series[0][1], 2)
        close_price = round(series[-1][1], 2)
        change_pct = round((close_price - open_price) / open_price * 100.0, 4) if open_price else 0.0
        scores = list(headlines.get(ticker, {}).values())
        summaries.append(
            {
                "ticker": ticker,
                "summary_date": day,
                "open_price": open_price,
                "close_price": close_price,
                "price_change_pct": change_pct,
                "avg_sentiment": round(sum(scores) / len(scores), 6) if scores else None,
                "article_count": len(scores),
            }
        )
    return summaries


def upsert_daily_summaries(summaries: list[dict]) -> int:
    if not summaries:
        return 0
    columns = ("ticker", "summary_date", "open_price", "close_price", "price_change_pct", "avg_sentiment", "article_count")
    sql = f"""
    INSERT INTO daily_summaries ({", ".join(columns)}) VALUES %s
    ON CONFLICT (ticker, summary_date) DO UPDATE SET
        open_price = EXCLUDED.open_price,
        close_price = EXCLUDED.close_price,
        price_change_pct = EXCLUDED.price_change_pct,
        avg_sentiment = EXCLUDED.avg_sentiment,
        article_count = EXCLUDED.article_count
    """
    conn = get_pg_connection()
    try:
        with conn, conn.cursor() as cur:
            execute_values(cur, sql, [tuple(s[c] for c in columns) for s in summaries])
        return len(summaries)
    finally:
        conn.close()


def cleanup_old_records(retention_days: int = 14) -> dict[str, int]:
    """Delete rows older than retention_days (UTC) from the three hot tables."""
    cutoff_utc = datetime.now(timezone.utc) - timedelta(days=retention_days)
    queries = {
        "stock_prices": "DELETE FROM stock_prices WHERE timestamp < %s",
        "news_events": "DELETE FROM news_events WHERE published_at < %s",
        "sentiment_rollups": "DELETE FROM sentiment_rollups WHERE window_end < %s",
    }
    deleted: dict[str, int] = {}
    conn = get_pg_connection()
    try:
        with conn, conn.cursor() as cur:
            for table, sql in queries.items():
                cur.execute(sql, (cutoff_utc,))
                deleted[table] = cur.rowcount
        return deleted
    finally:
        conn.close()


def run_eod_batch(bucket: str = "silver-parquet", retention_days: int = 14, day: date | None = None) -> dict:
    now_utc = datetime.now(timezone.utc)
    day = day or now_utc.date()
    fs = get_s3_filesystem()
    prices = read_day(fs, bucket, "stock_prices", day)
    news = read_day(fs, bucket, "news_events", day)
    summaries = compute_daily_summaries(prices, news, day)
    return {
        "run_at_utc": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "summary_date": day.isoformat(),
        "price_rows_read": len(prices),
        "news_rows_read": len(news),
        "upserted_daily_summaries": upsert_daily_summaries(summaries),
        "deleted_rows": cleanup_old_records(retention_days),
    }


if __name__ == "__main__":
    print("EOD batch completed:", run_eod_batch())
