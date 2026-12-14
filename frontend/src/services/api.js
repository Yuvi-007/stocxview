const API_BASE_URL = (
  import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/$/, '');
const REQUEST_TIMEOUT_MS = 3500;

const MOCK_STOCKS = [
  { ticker: 'RELIANCE.NS', company_name: 'Reliance Industries', sector: 'Energy', price: 2945.5, change_pct: 1.24, volume: 4821900, sentiment_score: 0.42, sentiment_label: 'BULLISH' },
  { ticker: 'TCS.NS', company_name: 'Tata Consultancy Services', sector: 'IT', price: 4112.8, change_pct: -0.38, volume: 1934200, sentiment_score: -0.18, sentiment_label: 'BEARISH' },
  { ticker: 'HDFCBANK.NS', company_name: 'HDFC Bank', sector: 'Banking', price: 1738.25, change_pct: 0.85, volume: 8120400, sentiment_score: 0.31, sentiment_label: 'BULLISH' },
  { ticker: 'INFY.NS', company_name: 'Infosys', sector: 'IT', price: 1894.1, change_pct: 1.62, volume: 5210300, sentiment_score: 0.56, sentiment_label: 'BULLISH' },
  { ticker: 'ICICIBANK.NS', company_name: 'ICICI Bank', sector: 'Banking', price: 1296.4, change_pct: 0.44, volume: 6340100, sentiment_score: 0.19, sentiment_label: 'BULLISH' },
  { ticker: 'KOTAKBANK.NS', company_name: 'Kotak Mahindra Bank', sector: 'Banking', price: 1789.0, change_pct: -0.61, volume: 3104500, sentiment_score: -0.24, sentiment_label: 'BEARISH' },
  { ticker: 'M&M.NS', company_name: 'Mahindra & Mahindra', sector: 'Auto', price: 3042.75, change_pct: 2.15, volume: 2890400, sentiment_score: 0.64, sentiment_label: 'BULLISH' },
  { ticker: 'BHARTIARTL.NS', company_name: 'Bharti Airtel', sector: 'Telecom', price: 1648.9, change_pct: 0.12, volume: 3741200, sentiment_score: 0.04, sentiment_label: 'NEUTRAL' },
  { ticker: 'ITC.NS', company_name: 'ITC Limited', sector: 'FMCG', price: 478.6, change_pct: -0.15, volume: 9412000, sentiment_score: 0.02, sentiment_label: 'NEUTRAL' },
  { ticker: 'SBIN.NS', company_name: 'State Bank of India', sector: 'Banking', price: 842.3, change_pct: 1.08, volume: 11204500, sentiment_score: 0.37, sentiment_label: 'BULLISH' },
];

const MOCK_NEWS = [
  { id: 'news-1', ticker: 'M&M.NS', headline: 'Mahindra & Mahindra SUV dispatches climb 18% YoY on strong demand', source: 'Economic Times', url: 'https://economictimes.indiatimes.com', sentiment_score: 0.64, sentiment_label: 'BULLISH', offsetMinutes: 6 },
  { id: 'news-2', ticker: 'KOTAKBANK.NS', headline: 'Kotak Mahindra Bank faces margin pressure as deposit costs edge higher', source: 'Mint', url: 'https://www.livemint.com', sentiment_score: -0.24, sentiment_label: 'BEARISH', offsetMinutes: 14 },
  { id: 'news-3', ticker: 'INFY.NS', headline: 'Infosys expands European cloud modernization deal with telecom major', source: 'Moneycontrol', url: 'https://www.moneycontrol.com', sentiment_score: 0.56, sentiment_label: 'BULLISH', offsetMinutes: 22 },
  { id: 'news-4', ticker: 'RELIANCE.NS', headline: 'Reliance retail and digital arms drive steady quarterly cash flow', source: 'Business Standard', url: 'https://www.business-standard.com', sentiment_score: 0.42, sentiment_label: 'BULLISH', offsetMinutes: 35 },
];

function utcMinutesAgo(minutes) {
  return new Date(Date.now() - minutes * 60_000).toISOString();
}

async function getJsonWithFallback(path, fallbackBuilder) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return { data, isMock: false, fetchedAtUtc: new Date().toISOString() };
  } catch {
    return { data: fallbackBuilder(), isMock: true, fetchedAtUtc: new Date().toISOString() };
  } finally {
    clearTimeout(timer);
  }
}

export function fetchHealth() {
  return getJsonWithFallback('/health', () => ({
    status: 'mock-fallback',
    postgres: 'offline (using mock)',
    timestamp: new Date().toISOString(),
  }));
}

export function fetchStocks() {
  return getJsonWithFallback('/api/stocks', () =>
    MOCK_STOCKS.map((item, idx) => ({ ...item, updated_at: utcMinutesAgo(idx) }))
  );
}

export function fetchStockHistory(ticker, minutes = 60) {
  const safeTicker = encodeURIComponent(ticker);
  return getJsonWithFallback(`/api/stocks/${safeTicker}/history?minutes=${minutes}`, () => {
    const stock = MOCK_STOCKS.find((s) => s.ticker === ticker) || MOCK_STOCKS[0];
    const prices = Array.from({ length: 12 }, (_, i) => ({
      timestamp: utcMinutesAgo((11 - i) * 5),
      price: Number((stock.price + Math.sin(i * 0.7) * (stock.price * 0.004)).toFixed(2)),
      volume: Math.round(stock.volume / 12 + i * 14500),
    }));
    const rollups = [45, 30, 15, 0].map((minsAgo, idx) => ({
      window_start: utcMinutesAgo(minsAgo + 15),
      window_end: utcMinutesAgo(minsAgo),
      avg_sentiment: Number((stock.sentiment_score + (idx - 1.5) * 0.06).toFixed(2)),
      article_count: 2 + (idx % 3),
    }));
    return { ticker: stock.ticker, prices, rollups };
  });
}

export function fetchNews(ticker = '', limit = 20) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (ticker) params.set('ticker', ticker);
  return getJsonWithFallback(`/api/news?${params.toString()}`, () =>
    MOCK_NEWS
      .filter((item) => !ticker || item.ticker === ticker)
      .slice(0, limit)
      .map(({ offsetMinutes, ...rest }) => ({ ...rest, published_at: utcMinutesAgo(offsetMinutes) }))
  );
}

export function fetchEodSummary(date = '') {
  const query = date ? `?date=${encodeURIComponent(date)}` : '';
  return getJsonWithFallback(`/api/summary/eod${query}`, () => {
    const tradeDate = new Date().toISOString().slice(0, 10);
    return MOCK_STOCKS.slice(0, 6).map((s) => ({
      ticker: s.ticker,
      trade_date: tradeDate,
      open_price: Number((s.price * 0.992).toFixed(2)),
      close_price: s.price,
      high_price: Number((s.price * 1.008).toFixed(2)),
      low_price: Number((s.price * 0.988).toFixed(2)),
      total_volume: s.volume,
      avg_sentiment: s.sentiment_score,
      article_count: 4,
    }));
  });
}