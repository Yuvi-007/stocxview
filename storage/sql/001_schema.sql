-- StocXView Frozen PostgreSQL Schema (Aligned to contracts/seed_data.sql — All timestamps UTC)

CREATE TABLE IF NOT EXISTS stock_prices (
    id BIGSERIAL PRIMARY KEY,
    ticker VARCHAR(20) NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    volume BIGINT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    UNIQUE (ticker, timestamp)
);

CREATE INDEX IF NOT EXISTS idx_prices_ticker_ts
    ON stock_prices (ticker, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_prices_timestamp
    ON stock_prices (timestamp);

CREATE TABLE IF NOT EXISTS news_events (
    url_hash VARCHAR(64) PRIMARY KEY,
    ticker VARCHAR(20) NOT NULL,
    headline TEXT NOT NULL,
    source VARCHAR(100) NOT NULL,
    url TEXT NOT NULL,
    sentiment_score DOUBLE PRECISION NOT NULL,
    sentiment_label VARCHAR(16) NOT NULL,
    published_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_news_ticker_ts
    ON news_events (ticker, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_news_published_at
    ON news_events (published_at);

CREATE TABLE IF NOT EXISTS sentiment_rollups (
    ticker VARCHAR(20) NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    avg_sentiment DOUBLE PRECISION NOT NULL,
    article_count INT NOT NULL,
    PRIMARY KEY (ticker, window_start)
);

CREATE INDEX IF NOT EXISTS idx_rollups_window_end
    ON sentiment_rollups (window_end);

CREATE TABLE IF NOT EXISTS daily_summaries (
    ticker VARCHAR(20) NOT NULL,
    summary_date DATE NOT NULL,
    open_price NUMERIC(12,2),
    close_price NUMERIC(12,2),
    price_change_pct DOUBLE PRECISION,
    avg_sentiment DOUBLE PRECISION,
    article_count INT,
    PRIMARY KEY (ticker, summary_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_summaries_date
    ON daily_summaries (summary_date DESC);