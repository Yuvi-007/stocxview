-- StocXView Phase 1 Frozen DDL + Day-1 Sample Seed Data (All timestamps UTC)

CREATE TABLE IF NOT EXISTS stock_prices (
    id BIGSERIAL PRIMARY KEY,
    ticker VARCHAR(20) NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    volume BIGINT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    UNIQUE (ticker, timestamp)
);
CREATE INDEX IF NOT EXISTS idx_prices_ticker_ts ON stock_prices (ticker, timestamp DESC);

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
CREATE INDEX IF NOT EXISTS idx_news_ticker_ts ON news_events (ticker, published_at DESC);

CREATE TABLE IF NOT EXISTS sentiment_rollups (
    ticker VARCHAR(20) NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    avg_sentiment DOUBLE PRECISION NOT NULL,
    article_count INT NOT NULL,
    PRIMARY KEY (ticker, window_start)
);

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

-- 1. Stock Prices (40 rows = 2 UTC ticks per Nifty 20 ticker)
INSERT INTO stock_prices (ticker, price, volume, timestamp) VALUES
('RELIANCE.NS',   2920.00, 110200, '2026-12-04T03:45:00Z'),
('RELIANCE.NS',   2952.40, 145600, '2026-12-04T04:15:00Z'),
('TCS.NS',        4120.50,  84100, '2026-12-04T03:45:00Z'),
('TCS.NS',        4158.00,  96400, '2026-12-04T04:15:00Z'),
('HDFCBANK.NS',   1740.00, 210500, '2026-12-04T03:45:00Z'),
('HDFCBANK.NS',   1728.60, 238900, '2026-12-04T04:15:00Z'),
('ICICIBANK.NS',  1295.00, 178000, '2026-12-04T03:45:00Z'),
('ICICIBANK.NS',  1312.25, 192300, '2026-12-04T04:15:00Z'),
('INFY.NS',       1885.00, 134200, '2026-12-04T03:45:00Z'),
('INFY.NS',       1910.50, 151000, '2026-12-04T04:15:00Z'),
('BHARTIARTL.NS', 1640.00,  95400, '2026-12-04T03:45:00Z'),
('BHARTIARTL.NS', 1662.80, 112000, '2026-12-04T04:15:00Z'),
('SBIN.NS',        845.00, 310000, '2026-12-04T03:45:00Z'),
('SBIN.NS',        852.40, 342500, '2026-12-04T04:15:00Z'),
('ITC.NS',         482.50, 290100, '2026-12-04T03:45:00Z'),
('ITC.NS',         479.80, 305400, '2026-12-04T04:15:00Z'),
('LT.NS',         3680.00,  64200, '2026-12-04T03:45:00Z'),
('LT.NS',         3715.50,  71800, '2026-12-04T04:15:00Z'),
('HINDUNILVR.NS', 2490.00,  58300, '2026-12-04T03:45:00Z'),
('HINDUNILVR.NS', 2478.20,  61200, '2026-12-04T04:15:00Z'),
('BAJFINANCE.NS', 7120.00,  49500, '2026-12-04T03:45:00Z'),
('BAJFINANCE.NS', 7195.00,  58900, '2026-12-04T04:15:00Z'),
('AXISBANK.NS',   1180.00, 162000, '2026-12-04T03:45:00Z'),
('AXISBANK.NS',   1172.40, 174500, '2026-12-04T04:15:00Z'),
('KOTAKBANK.NS',  1790.00,  89200, '2026-12-04T03:45:00Z'),
('KOTAKBANK.NS',  1794.50,  91400, '2026-12-04T04:15:00Z'),
('MARUTI.NS',    11420.00,  22400, '2026-12-04T03:45:00Z'),
('MARUTI.NS',    11510.00,  25600, '2026-12-04T04:15:00Z'),
('SUNPHARMA.NS',  1820.00,  73100, '2026-12-04T03:45:00Z'),
('SUNPHARMA.NS',  1836.75,  79800, '2026-12-04T04:15:00Z'),
('HCLTECH.NS',    1860.00,  88400, '2026-12-04T03:45:00Z'),
('HCLTECH.NS',    1874.20,  94200, '2026-12-04T04:15:00Z'),
('TITAN.NS',      3410.00,  41200, '2026-12-04T03:45:00Z'),
('TITAN.NS',      3388.50,  46800, '2026-12-04T04:15:00Z'),
('NTPC.NS',        392.00, 265000, '2026-12-04T03:45:00Z'),
('NTPC.NS',        398.60, 289400, '2026-12-04T04:15:00Z'),
('M&M.NS',        2980.00,  67900, '2026-12-04T03:45:00Z'),
('M&M.NS',        3025.00,  74300, '2026-12-04T04:15:00Z'),
('WIPRO.NS',       568.00, 198000, '2026-12-04T03:45:00Z'),
('WIPRO.NS',       565.40, 204100, '2026-12-04T04:15:00Z')
ON CONFLICT (ticker, timestamp) DO NOTHING;

-- 2. News Events (12 rows including MARKET_GENERAL; VADER thresholds enforced)
INSERT INTO news_events (url_hash, ticker, headline, source, url, sentiment_score, sentiment_label, published_at) VALUES
('1111111111111111111111111111111111111111111111111111111111111101', 'RELIANCE.NS',    'Jio announces strong 5G enterprise cloud partnership across India',         'Economic Times', 'https://economictimes.indiatimes.com/seed/1',  0.64, 'POSITIVE', '2026-12-04T03:50:00Z'),
('1111111111111111111111111111111111111111111111111111111111111102', 'TCS.NS',         'TCS wins multi-year European banking AI modernization deal',              'Livemint',       'https://www.livemint.com/seed/2',              0.58, 'POSITIVE', '2026-12-04T03:52:00Z'),
('1111111111111111111111111111111111111111111111111111111111111103', 'HDFCBANK.NS',    'HDFC Bank faces margin pressure amid slower deposit growth',              'Moneycontrol',   'https://www.moneycontrol.com/seed/3',         -0.42, 'NEGATIVE', '2026-12-04T03:55:00Z'),
('1111111111111111111111111111111111111111111111111111111111111104', 'INFY.NS',        'Infosys raises FY revenue guidance on resilient cloud demand',            'Economic Times', 'https://economictimes.indiatimes.com/seed/4',  0.51, 'POSITIVE', '2026-12-04T03:58:00Z'),
('1111111111111111111111111111111111111111111111111111111111111105', 'BHARTIARTL.NS',  'Airtel reports healthy ARPU expansion in latest quarterly update',        'Livemint',       'https://www.livemint.com/seed/5',              0.46, 'POSITIVE', '2026-12-04T04:01:00Z'),
('1111111111111111111111111111111111111111111111111111111111111106', 'SBIN.NS',        'State Bank of India keeps lending rates unchanged ahead of RBI meet',     'Moneycontrol',   'https://www.moneycontrol.com/seed/6',          0.00, 'NEUTRAL',  '2026-12-04T04:03:00Z'),
('1111111111111111111111111111111111111111111111111111111111111107', 'LT.NS',          'L&T secures major metro rail infrastructure contract in Maharashtra',     'Economic Times', 'https://economictimes.indiatimes.com/seed/7',  0.49, 'POSITIVE', '2026-12-04T04:05:00Z'),
('1111111111111111111111111111111111111111111111111111111111111108', 'HINDUNILVR.NS',  'HUL warns of weak urban FMCG demand and rising input costs',              'Livemint',       'https://www.livemint.com/seed/8',             -0.54, 'NEGATIVE', '2026-12-04T04:07:00Z'),
('1111111111111111111111111111111111111111111111111111111111111109', 'BAJFINANCE.NS',  'Bajaj Finance posts record festive consumer loan disbursements',          'Moneycontrol',   'https://www.moneycontrol.com/seed/9',          0.44, 'POSITIVE', '2026-12-04T04:09:00Z'),
('1111111111111111111111111111111111111111111111111111111111111110', 'TITAN.NS',       'Titan jewelry sales slip slightly as gold prices stay elevated',          'Economic Times', 'https://economictimes.indiatimes.com/seed/10',-0.21, 'NEGATIVE', '2026-12-04T04:11:00Z'),
('1111111111111111111111111111111111111111111111111111111111111111', 'MARKET_GENERAL', 'Nifty 50 opens steady as investors await RBI policy commentary',          'Livemint',       'https://www.livemint.com/seed/11',             0.02, 'NEUTRAL',  '2026-12-04T04:12:00Z'),
('1111111111111111111111111111111111111111111111111111111111111112', 'MARKET_GENERAL', 'Foreign institutional investors turn net buyers in Indian equities',      'Moneycontrol',   'https://www.moneycontrol.com/seed/12',         0.31, 'POSITIVE', '2026-12-04T04:14:00Z')
ON CONFLICT (url_hash) DO NOTHING;

-- 3. Sentiment Rollups (10 rows = 15-min sliding windows)
INSERT INTO sentiment_rollups (ticker, window_start, window_end, avg_sentiment, article_count) VALUES
('RELIANCE.NS',   '2026-12-04T03:45:00Z', '2026-12-04T04:00:00Z',  0.64, 1),
('RELIANCE.NS',   '2026-12-04T03:50:00Z', '2026-12-04T04:05:00Z',  0.64, 1),
('TCS.NS',        '2026-12-04T03:45:00Z', '2026-12-04T04:00:00Z',  0.58, 1),
('HDFCBANK.NS',   '2026-12-04T03:45:00Z', '2026-12-04T04:00:00Z', -0.42, 1),
('INFY.NS',       '2026-12-04T03:50:00Z', '2026-12-04T04:05:00Z',  0.51, 1),
('BHARTIARTL.NS', '2026-12-04T03:55:00Z', '2026-12-04T04:10:00Z',  0.46, 1),
('SBIN.NS',       '2026-12-04T03:55:00Z', '2026-12-04T04:10:00Z',  0.00, 1),
('LT.NS',         '2026-12-04T04:00:00Z', '2026-12-04T04:15:00Z',  0.49, 1),
('HINDUNILVR.NS', '2026-12-04T04:00:00Z', '2026-12-04T04:15:00Z', -0.54, 1),
('BAJFINANCE.NS', '2026-12-04T04:00:00Z', '2026-12-04T04:15:00Z',  0.44, 1)
ON CONFLICT (ticker, window_start) DO NOTHING;

-- 4. Daily Summaries (5 rows for Day-1 Airflow EOD Insights Strip)
INSERT INTO daily_summaries (ticker, summary_date, open_price, close_price, price_change_pct, avg_sentiment, article_count) VALUES
('RELIANCE.NS',   '2026-12-03', 2890.00, 2920.00,  1.04,  0.52, 4),
('TCS.NS',        '2026-12-03', 4095.00, 4120.50,  0.62,  0.41, 3),
('HDFCBANK.NS',   '2026-12-03', 1755.00, 1740.00, -0.85, -0.33, 3),
('INFY.NS',       '2026-12-03', 1860.00, 1885.00,  1.34,  0.47, 2),
('BAJFINANCE.NS', '2026-12-03', 7050.00, 7120.00,  0.99,  0.38, 2)
ON CONFLICT (ticker, summary_date) DO NOTHING;