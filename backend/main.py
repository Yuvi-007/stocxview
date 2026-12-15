import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg2 import Error as PsycopgError

from db import get_db_connection, get_mode

ALIASES_FILE = Path(__file__).resolve().parent.parent / "contracts" / "aliases.json"
NIFTY20 = json.loads(ALIASES_FILE.read_text(encoding="utf-8"))["tickers"]

app = FastAPI(title="StocXView Backend API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

RANGE_DELTAS: dict[str, timedelta] = {
    "1H": timedelta(hours=1),
    "3H": timedelta(hours=3),
    "1D": timedelta(days=1),
}


def to_utc_iso(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return str(value)


def to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    return float(value) if isinstance(value, Decimal) else float(value)


def sentiment_label(score: Optional[float]) -> str:
    if score is None:
        return "NEUTRAL"
    if score >= 0.05:
        return "POSITIVE"
    if score <= -0.05:
        return "NEGATIVE"
    return "NEUTRAL"


def query(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    except PsycopgError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc.pgerror or exc}") from exc


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    row = query(
        """
        SELECT
            (SELECT count(*) FROM stock_prices) AS stock_prices,
            (SELECT count(*) FROM news_events) AS news_events,
            (SELECT count(*) FROM sentiment_rollups) AS sentiment_rollups,
            (SELECT count(*) FROM daily_summaries) AS daily_summaries,
            (SELECT count(DISTINCT ticker) FROM stock_prices WHERE ticker = ANY(%s)) AS active_tickers,
            (SELECT count(*) FROM news_events WHERE published_at >= date_trunc('day', now())) AS news_count_today,
            GREATEST(
                (SELECT max(timestamp) FROM stock_prices),
                (SELECT max(published_at) FROM news_events)
            ) AS last_updated_at
        """,
        (NIFTY20,),
    )[0]
    return {
        "mode": get_mode(),
        "status": "healthy",
        "active_tickers": int(row["active_tickers"]),
        "news_count_today": int(row["news_count_today"]),
        "last_updated_at": to_utc_iso(row["last_updated_at"]),
        "counts": {
            "stock_prices": int(row["stock_prices"]),
            "news_events": int(row["news_events"]),
            "sentiment_rollups": int(row["sentiment_rollups"]),
            "daily_summaries": int(row["daily_summaries"]),
        },
    }


@app.get("/api/tickers")
def get_tickers() -> list[dict[str, Any]]:
    rows = query(
        """
        WITH latest AS (
            SELECT DISTINCT ON (ticker) ticker, price, volume, timestamp
            FROM stock_prices
            WHERE ticker = ANY(%s)
            ORDER BY ticker, timestamp DESC
        ),
        day_ticks AS (
            SELECT DISTINCT ON (p.ticker)
                p.ticker,
                p.price AS open_price,
                count(*) OVER (PARTITION BY p.ticker) AS tick_count
            FROM stock_prices p
            JOIN latest l ON l.ticker = p.ticker AND p.timestamp >= date_trunc('day', l.timestamp)
            ORDER BY p.ticker, p.timestamp ASC
        ),
        sentiment AS (
            SELECT DISTINCT ON (ticker) ticker, avg_sentiment, article_count
            FROM sentiment_rollups
            ORDER BY ticker, window_end DESC
        )
        SELECT l.ticker, l.price, l.volume, l.timestamp, d.open_price, d.tick_count,
               s.avg_sentiment, s.article_count
        FROM latest l
        JOIN day_ticks d ON d.ticker = l.ticker
        LEFT JOIN sentiment s ON s.ticker = l.ticker
        ORDER BY l.ticker
        """,
        (NIFTY20,),
    )

    result = []
    for r in rows:
        price = to_float(r["price"])
        open_price = to_float(r["open_price"])
        tick_count = int(r["tick_count"])
        change_pct = 0.0
        if tick_count > 1 and open_price:
            change_pct = round((price - open_price) / open_price * 100.0, 4)
        avg_sentiment = to_float(r["avg_sentiment"])
        result.append(
            {
                "ticker": r["ticker"],
                "price": price,
                "change_pct": change_pct,
                "volume": int(r["volume"]),
                "avg_sentiment": avg_sentiment,
                "sentiment_label": sentiment_label(avg_sentiment),
                "article_count": int(r["article_count"] or 0),
                "updated_at": to_utc_iso(r["timestamp"]),
                "tick_count": tick_count,
            }
        )
    return result


@app.get("/api/company/{ticker}/chart")
def get_company_chart(
    ticker: str,
    range: Literal["1H", "3H", "1D"] = Query(default="1D"),
) -> dict[str, Any]:
    symbol = ticker.strip().upper()
    if symbol not in NIFTY20:
        raise HTTPException(status_code=404, detail=f"Unknown ticker {symbol}")

    delta = RANGE_DELTAS[range]
    latest = query("SELECT max(timestamp) AS ts FROM stock_prices WHERE ticker = %s", (symbol,))[0]["ts"]
    now = datetime.now(timezone.utc)
    end = now if latest is None or latest >= now - delta else latest
    start = end - delta

    prices = query(
        """
        SELECT timestamp, price, volume FROM stock_prices
        WHERE ticker = %s AND timestamp >= %s AND timestamp <= %s
        ORDER BY timestamp
        """,
        (symbol, start, end),
    )
    sentiment = query(
        """
        SELECT window_start, avg_sentiment, article_count FROM sentiment_rollups
        WHERE ticker = %s AND window_end >= %s AND window_start <= %s
        ORDER BY window_start
        """,
        (symbol, start, end),
    )
    return {
        "ticker": symbol,
        "prices": [
            {"ts": to_utc_iso(p["timestamp"]), "price": to_float(p["price"]), "volume": int(p["volume"])}
            for p in prices
        ],
        "sentiment": [
            {
                "window_start": to_utc_iso(s["window_start"]),
                "avg_sentiment": to_float(s["avg_sentiment"]),
                "article_count": int(s["article_count"]),
            }
            for s in sentiment
        ],
    }


@app.get("/api/news/feed")
def get_news_feed(
    ticker: str = Query(default=""),
    sentiment: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    clauses = []
    params: list[Any] = []
    if ticker.strip():
        clauses.append("ticker = %s")
        params.append(ticker.strip().upper())
    if sentiment.strip():
        clauses.append("sentiment_label = %s")
        params.append(sentiment.strip().upper())
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

    rows = query(
        f"""
        SELECT url_hash, ticker, headline, source, url, sentiment_score, sentiment_label, published_at
        FROM news_events
        {where_sql}
        ORDER BY published_at DESC
        LIMIT %s
        """,
        tuple(params),
    )
    return [
        {
            "url_hash": r["url_hash"],
            "ticker": r["ticker"],
            "headline": r["headline"],
            "source": r["source"],
            "url": r["url"],
            "sentiment_score": to_float(r["sentiment_score"]),
            "sentiment_label": r["sentiment_label"],
            "published_at": to_utc_iso(r["published_at"]),
        }
        for r in rows
    ]


@app.get("/api/summaries/daily")
def get_daily_summaries(
    ticker: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    params: list[Any] = []
    where_sql = ""
    if ticker.strip():
        where_sql = "WHERE ticker = %s"
        params.append(ticker.strip().upper())
    params.append(limit)

    rows = query(
        f"""
        SELECT ticker, summary_date, open_price, close_price, price_change_pct, avg_sentiment, article_count
        FROM daily_summaries
        {where_sql}
        ORDER BY summary_date DESC, ticker
        LIMIT %s
        """,
        tuple(params),
    )
    return [
        {
            "ticker": r["ticker"],
            "summary_date": r["summary_date"].isoformat(),
            "price_change_pct": to_float(r["price_change_pct"]),
            "avg_sentiment": to_float(r["avg_sentiment"]),
            "article_count": int(r["article_count"] or 0),
            "open_price": to_float(r["open_price"]),
            "close_price": to_float(r["close_price"]),
        }
        for r in rows
    ]
