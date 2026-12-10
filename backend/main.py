from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg2 import Error as PsycopgError

from db import get_db_connection, get_mode

app = FastAPI(title="StocXView Backend API", version="0.1.0")

ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RANGE_DELTAS: dict[str, timedelta] = {
    "1H": timedelta(hours=1),
    "3H": timedelta(hours=3),
    "1D": timedelta(days=1),
}


def to_utc_iso(value: Any) -> Optional[str]:
    """Convert a datetime/date/string value to strict UTC ISO-8601 string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        dt_utc = dt.astimezone(timezone.utc)
        return dt_utc.isoformat().replace("+00:00", "Z")
    return str(value)


def to_float(value: Any, default: float = 0.0) -> float:
    """Safely convert Numeric/Decimal/int/float to float."""
    if value is None:
        return default
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def score_to_sentiment_label(score: Optional[float]) -> str:
    """Classify VADER compound sentiment score using standard thresholds."""
    if score is None:
        return "NEUTRAL"
    if score >= 0.05:
        return "POSITIVE"
    if score <= -0.05:
        return "NEGATIVE"
    return "NEUTRAL"


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    """Return service status, execution mode, and table row counts."""
    mode = get_mode()
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    (SELECT count(*) FROM stock_prices) AS stock_prices_count,
                    (SELECT count(*) FROM news_events) AS news_events_count,
                    (SELECT count(*) FROM sentiment_rollups) AS sentiment_rollups_count,
                    (SELECT count(*) FROM daily_summaries) AS daily_summaries_count
                """
            )
            counts = dict(cur.fetchone() or {})
    except PsycopgError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    return {
        "status": "ok",
        "mode": mode,
        "database": "connected",
        "timezone": "UTC",
        "timestamp": to_utc_iso(datetime.now(timezone.utc)),
        "counts": {
            "stock_prices": int(counts.get("stock_prices_count", 0)),
            "news_events": int(counts.get("news_events_count", 0)),
            "sentiment_rollups": int(counts.get("sentiment_rollups_count", 0)),
            "daily_summaries": int(counts.get("daily_summaries_count", 0)),
        },
    }


@app.get("/api/tickers")
def get_tickers() -> dict[str, Any]:
    """Return latest price, change_pct, and VADER sentiment per ticker."""
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                WITH ordered_prices AS (
                    SELECT
                        ticker,
                        price,
                        volume,
                        timestamp,
                        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY timestamp DESC, id DESC) AS rn_desc,
                        ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY timestamp ASC, id ASC) AS rn_asc,
                        COUNT(*) OVER (PARTITION BY ticker) AS tick_count
                    FROM stock_prices
                ),
                latest_prices AS (
                    SELECT
                        d.ticker,
                        d.price AS latest_price,
                        d.volume AS latest_volume,
                        d.timestamp AS latest_timestamp,
                        d.tick_count,
                        a.price AS earliest_price
                    FROM ordered_prices d
                    JOIN ordered_prices a
                      ON d.ticker = a.ticker
                     AND a.rn_asc = 1
                    WHERE d.rn_desc = 1
                ),
                latest_sentiment AS (
                    SELECT DISTINCT ON (ticker)
                        ticker,
                        avg_sentiment,
                        article_count,
                        window_end
                    FROM sentiment_rollups
                    ORDER BY ticker, window_end DESC, window_start DESC
                )
                SELECT
                    lp.ticker,
                    lp.latest_price,
                    lp.latest_volume,
                    lp.latest_timestamp,
                    lp.tick_count,
                    lp.earliest_price,
                    ls.avg_sentiment,
                    ls.article_count,
                    ls.window_end AS sentiment_window_end
                FROM latest_prices lp
                LEFT JOIN latest_sentiment ls
                  ON lp.ticker = ls.ticker
                ORDER BY lp.ticker ASC
                """
            )
            rows = cur.fetchall()
    except PsycopgError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load tickers: {exc}") from exc

    tickers_out: list[dict[str, Any]] = []
    for row in rows:
        tick_count = int(row["tick_count"] or 0)
        latest_price = to_float(row["latest_price"])
        earliest_price = to_float(row["earliest_price"])

        if tick_count <= 1 or earliest_price == 0.0:
            change_pct = 0.0
        else:
            change_pct = round(((latest_price - earliest_price) / earliest_price) * 100.0, 4)

        sentiment_score = (
            to_float(row["avg_sentiment"]) if row["avg_sentiment"] is not None else None
        )
        sentiment_label = score_to_sentiment_label(sentiment_score)

        tickers_out.append(
            {
                "ticker": row["ticker"],
                "price": latest_price,
                "volume": int(row["latest_volume"] or 0),
                "change_pct": change_pct,
                "tick_count": tick_count,
                "sentiment_score": sentiment_score,
                "sentiment_label": sentiment_label,
                "article_count": int(row["article_count"] or 0),
                "timestamp": to_utc_iso(row["latest_timestamp"]),
                "sentiment_updated_at": to_utc_iso(row["sentiment_window_end"]),
            }
        )

    return {
        "mode": get_mode(),
        "count": len(tickers_out),
        "tickers": tickers_out,
    }


@app.get("/api/company/{ticker}/chart")
def get_company_chart(
    ticker: str,
    range: Literal["1H", "3H", "1D"] = Query(default="1H"),
) -> dict[str, Any]:
    """Return chart points for a ticker over 1H, 3H, or 1D in UTC ISO-8601."""
    normalized_ticker = ticker.strip().upper()
    delta = RANGE_DELTAS[range]
    now_utc = datetime.now(timezone.utc)
    live_cutoff = now_utc - delta

    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT price, volume, timestamp
                FROM stock_prices
                WHERE UPPER(ticker) = %s
                  AND timestamp >= %s
                ORDER BY timestamp ASC, id ASC
                """,
                (normalized_ticker, live_cutoff),
            )
            rows = cur.fetchall()
            anchor_mode = "live_utc"

            if not rows:
                cur.execute(
                    """
                    SELECT MAX(timestamp) AS max_ts
                    FROM stock_prices
                    WHERE UPPER(ticker) = %s
                    """,
                    (normalized_ticker,),
                )
                max_row = cur.fetchone()
                max_ts = max_row["max_ts"] if max_row else None

                if max_ts is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"No price data found for ticker {normalized_ticker}",
                    )

                max_ts_utc = (
                    max_ts
                    if max_ts.tzinfo is not None
                    else max_ts.replace(tzinfo=timezone.utc)
                ).astimezone(timezone.utc)
                seeded_cutoff = max_ts_utc - delta
                anchor_mode = "latest_data_anchor"

                cur.execute(
                    """
                    SELECT price, volume, timestamp
                    FROM stock_prices
                    WHERE UPPER(ticker) = %s
                      AND timestamp >= %s
                    ORDER BY timestamp ASC, id ASC
                    """,
                    (normalized_ticker, seeded_cutoff),
                )
                rows = cur.fetchall()
    except HTTPException:
        raise
    except PsycopgError as exc:
        raise HTTPException(
            status_code=500, detail=f"Failed to load chart for {normalized_ticker}: {exc}"
        ) from exc

    points = [
        {
            "timestamp": to_utc_iso(r["timestamp"]),
            "price": to_float(r["price"]),
            "volume": int(r["volume"] or 0),
        }
        for r in rows
    ]

    return {
        "ticker": normalized_ticker,
        "range": range,
        "anchor_mode": anchor_mode,
        "count": len(points),
        "points": points,
    }


@app.get("/api/news/feed")
def get_news_feed(
    ticker: Optional[str] = Query(default=""),
    sentiment: Optional[str] = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Return news events ordered by published_at DESC."""
    normalized_ticker = (ticker or "").strip().upper()
    normalized_sentiment = (sentiment or "").strip().upper()

    clauses: list[str] = []
    params: list[Any] = []

    if normalized_ticker:
        clauses.append("UPPER(ticker) = %s")
        params.append(normalized_ticker)
    else:
        clauses.append("(ticker IS NULL OR ticker <> '')")

    if normalized_sentiment:
        clauses.append("UPPER(sentiment_label) = %s")
        params.append(normalized_sentiment)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    url_hash,
                    COALESCE(NULLIF(ticker, ''), 'MARKET_GENERAL') AS ticker,
                    headline,
                    source,
                    url,
                    sentiment_score,
                    COALESCE(
                        NULLIF(UPPER(sentiment_label), ''),
                        'NEUTRAL'
                    ) AS sentiment_label,
                    published_at
                FROM news_events
                {where_sql}
                ORDER BY published_at DESC
                LIMIT %s
                """,
                tuple(params),
            )
            rows = cur.fetchall()
    except PsycopgError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load news feed: {exc}") from exc

    articles = [
        {
            "url_hash": r["url_hash"],
            "ticker": r["ticker"],
            "headline": r["headline"],
            "source": r["source"],
            "url": r["url"],
            "sentiment_score": to_float(r["sentiment_score"]),
            "sentiment_label": score_to_sentiment_label(
                to_float(r["sentiment_score"]) if r["sentiment_score"] is not None else None
            )
            if not r["sentiment_label"]
            else str(r["sentiment_label"]).upper(),
            "published_at": to_utc_iso(r["published_at"]),
        }
        for r in rows
    ]

    return {
        "ticker_filter": normalized_ticker or "ALL_INCLUDING_MARKET_GENERAL",
        "sentiment_filter": normalized_sentiment or "ALL",
        "count": len(articles),
        "articles": articles,
    }


@app.get("/api/summaries/daily")
def get_daily_summaries(
    ticker: Optional[str] = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Return daily summary records ordered by summary_date DESC."""
    normalized_ticker = (ticker or "").strip().upper()
    params: list[Any] = []
    where_sql = ""

    if normalized_ticker:
        where_sql = "WHERE UPPER(ticker) = %s"
        params.append(normalized_ticker)

    params.append(limit)

    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    ticker,
                    summary_date,
                    open_price,
                    close_price,
                    price_change_pct,
                    avg_sentiment,
                    article_count
                FROM daily_summaries
                {where_sql}
                ORDER BY summary_date DESC, ticker ASC
                LIMIT %s
                """,
                tuple(params),
            )
            rows = cur.fetchall()
    except PsycopgError as exc:
        raise HTTPException(
            status_code=500, detail=f"Failed to load daily summaries: {exc}"
        ) from exc

    summaries = [
        {
            "ticker": r["ticker"],
            "summary_date": str(r["summary_date"]),
            "open_price": to_float(r["open_price"]),
            "close_price": to_float(r["close_price"]),
            "price_change_pct": to_float(r["price_change_pct"]),
            "avg_sentiment": to_float(r["avg_sentiment"]),
            "article_count": int(r["article_count"] or 0),
        }
        for r in rows
    ]

    return {
        "count": len(summaries),
        "summaries": summaries,
    }