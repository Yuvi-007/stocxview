mkdir -p storage/sql
cat <<'EOF' > storage/sql/001_schema.sql
CREATE TABLE IF NOT EXISTS stock_prices (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    price NUMERIC(18, 4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    event_time TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() AT TIME ZONE 'UTC'),
    CONSTRAINT uq_stock_prices_symbol_event_time UNIQUE (symbol, event_time)
);

CREATE INDEX IF NOT EXISTS idx_stock_prices_symbol_event_time
    ON stock_prices (symbol, event_time DESC);

CREATE INDEX IF NOT EXISTS idx_stock_prices_event_time
    ON stock_prices (event_time);

CREATE TABLE IF NOT EXISTS news_events (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    headline TEXT NOT NULL,
    source VARCHAR(128),
    url TEXT,
    published_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() AT TIME ZONE 'UTC'),
    CONSTRAINT uq_news_events_symbol_published_headline UNIQUE (symbol, published_at, headline)
);

CREATE INDEX IF NOT EXISTS idx_news_events_symbol_published_at
    ON news_events (symbol, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_news_events_published_at
    ON news_events (published_at);

CREATE TABLE IF NOT EXISTS sentiment_rollups (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    avg_sentiment DOUBLE PRECISION NOT NULL,
    article_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() AT TIME ZONE 'UTC'),
    CONSTRAINT uq_sentiment_rollups_symbol_window UNIQUE (symbol, window_start, window_end)
);

CREATE INDEX IF NOT EXISTS idx_sentiment_rollups_symbol_window_end
    ON sentiment_rollups (symbol, window_end DESC);

CREATE INDEX IF NOT EXISTS idx_sentiment_rollups_window_end
    ON sentiment_rollups (window_end);

CREATE TABLE IF NOT EXISTS daily_summaries (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    summary_date DATE NOT NULL,
    open_price NUMERIC(18, 4) NOT NULL,
    close_price NUMERIC(18, 4) NOT NULL,
    price_change_pct DOUBLE PRECISION NOT NULL,
    avg_sentiment DOUBLE PRECISION NOT NULL,
    article_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() AT TIME ZONE 'UTC'),
    CONSTRAINT uq_daily_summaries_symbol_date UNIQUE (symbol, summary_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_summaries_symbol_date
    ON daily_summaries (symbol, summary_date DESC);
EOF