import { isNumber } from './format';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');

const TIMEOUT_MS = 8000;

let connection = { online: true, lastOkAt: null, mode: null };
const listeners = new Set();

function report(patch) {
  connection = { ...connection, ...patch };
  listeners.forEach((listener) => listener());
}

export function subscribeConnection(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getConnection() {
  return connection;
}

async function getJson(path) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });
  } catch (error) {
    report({ online: false });
    throw error;
  } finally {
    clearTimeout(timer);
  }
  report({ online: true, lastOkAt: new Date().toISOString() });
  if (!response.ok) {
    const error = new Error(`The server answered ${response.status} for ${path}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function query(params) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) search.set(key, String(value));
  });
  const text = search.toString();
  return text ? `?${text}` : '';
}

function list(value) {
  return Array.isArray(value) ? value : [];
}

function num(value) {
  const n = typeof value === 'string' ? Number(value) : value;
  return isNumber(n) ? n : null;
}

export async function getStatus() {
  const raw = await getJson('/api/status');
  const mode = String(raw?.mode ?? '').toUpperCase() || null;
  if (mode) report({ mode });
  return {
    status: raw?.status ?? 'unknown',
    mode: mode ?? 'UNKNOWN',
    database: raw?.database ?? 'unknown',
    timestamp: raw?.timestamp ?? null,
    counts: raw?.counts ?? {},
  };
}

export async function getTickers() {
  const raw = await getJson('/api/tickers');
  if (raw?.mode) report({ mode: String(raw.mode).toUpperCase() });
  return list(raw?.tickers)
    .filter((row) => row && typeof row.ticker === 'string')
    .map((row) => ({
      ticker: row.ticker,
      price: num(row.price),
      volume: num(row.volume),
      changePct: num(row.change_pct),
      tickCount: num(row.tick_count) ?? 0,
      sentimentScore: num(row.sentiment_score),
      sentimentLabel: row.sentiment_label ?? null,
      articleCount: num(row.article_count) ?? 0,
      timestamp: row.timestamp ?? null,
      sentimentUpdatedAt: row.sentiment_updated_at ?? null,
    }));
}

export async function getChart(ticker, range) {
  const raw = await getJson(`/api/company/${encodeURIComponent(ticker)}/chart${query({ range })}`);
  return {
    anchorMode: raw?.anchor_mode ?? null,
    points: list(raw?.points)
      .map((p) => ({ time: Date.parse(p?.timestamp), timestamp: p?.timestamp, price: num(p?.price), volume: num(p?.volume) }))
      .filter((p) => Number.isFinite(p.time) && p.price !== null)
      .sort((a, b) => a.time - b.time),
  };
}

export async function getNews({ ticker = '', sentiment = '', limit = 50 } = {}) {
  const raw = await getJson(`/api/news/feed${query({ ticker, sentiment, limit })}`);
  return list(raw?.articles)
    .filter((a) => a && a.headline)
    .map((a) => ({
      id: a.url_hash ?? `${a.ticker}-${a.published_at}-${a.headline}`,
      ticker: a.ticker ?? 'MARKET_GENERAL',
      headline: a.headline,
      source: a.source ?? 'Unknown source',
      url: typeof a.url === 'string' && /^https?:\/\//.test(a.url) ? a.url : null,
      score: num(a.sentiment_score),
      label: a.sentiment_label ?? null,
      publishedAt: a.published_at ?? null,
    }));
}

export async function getDailySummaries({ ticker = '', limit = 50 } = {}) {
  const raw = await getJson(`/api/summaries/daily${query({ ticker, limit })}`);
  return list(raw?.summaries)
    .filter((s) => s && s.ticker)
    .map((s) => ({
      ticker: s.ticker,
      date: s.summary_date ?? null,
      open: num(s.open_price),
      close: num(s.close_price),
      changePct: num(s.price_change_pct),
      avgSentiment: num(s.avg_sentiment),
      articleCount: num(s.article_count) ?? 0,
    }));
}
