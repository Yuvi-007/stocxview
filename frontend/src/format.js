const IST = 'Asia/Kolkata';

export function toDate(utc) {
  if (!utc) return null;
  const text = String(utc);
  const hasZone = /Z$|[+-]\d{2}:?\d{2}$/.test(text);
  const date = new Date(hasZone ? text : `${text}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

function istParts(date, options) {
  return new Intl.DateTimeFormat('en-IN', { timeZone: IST, ...options }).format(date);
}

function istDayKey(date) {
  return istParts(date, { year: 'numeric', month: '2-digit', day: '2-digit' });
}

export function istTime(utc) {
  const date = toDate(utc);
  if (!date) return '—';
  return istParts(date, { hour: 'numeric', minute: '2-digit', hour12: true }).toLowerCase();
}

export function istDateTime(utc) {
  const date = toDate(utc);
  if (!date) return '—';
  const time = `${istTime(utc)} IST`;
  if (istDayKey(date) === istDayKey(new Date())) return time;
  return `${time}, ${istParts(date, { day: 'numeric', month: 'short' })}`;
}

export function calendarDate(isoDate) {
  if (!isoDate) return '—';
  const date = new Date(`${String(isoDate).slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return String(isoDate);
  return new Intl.DateTimeFormat('en-IN', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' }).format(date);
}

export function isNumber(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

export function rupees(value) {
  if (!isNumber(value)) return '—';
  return `₹${value.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function compactNumber(value) {
  if (!isNumber(value)) return '—';
  if (value >= 1e7) return `${(value / 1e7).toFixed(2)} crore`;
  if (value >= 1e5) return `${(value / 1e5).toFixed(2)} lakh`;
  return value.toLocaleString('en-IN');
}

export function signedPercent(value) {
  if (!isNumber(value)) return '—';
  const sign = value > 0 ? '+' : value < 0 ? '−' : '';
  return `${sign}${Math.abs(value).toFixed(2)}%`;
}

export function direction(value) {
  if (!isNumber(value) || Math.abs(value) < 0.005) return 'flat';
  return value > 0 ? 'up' : 'down';
}

export const MOODS = {
  POSITIVE: { label: 'Positive', tone: 'up' },
  NEGATIVE: { label: 'Negative', tone: 'down' },
  NEUTRAL: { label: 'Neutral', tone: 'neutral' },
  NONE: { label: 'No news yet', tone: 'none' },
};

export function moodFromScore(score) {
  if (!isNumber(score)) return 'NONE';
  if (score >= 0.05) return 'POSITIVE';
  if (score <= -0.05) return 'NEGATIVE';
  return 'NEUTRAL';
}

export function moodOf(label, score, articleCount) {
  if (articleCount === 0 || !isNumber(score)) return 'NONE';
  const upper = String(label ?? '').toUpperCase();
  return MOODS[upper] && upper !== 'NONE' ? upper : moodFromScore(score);
}

export function score(value) {
  if (!isNumber(value)) return '—';
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${Math.abs(value).toFixed(2)}`;
}

export const MODE_COPY = {
  REPLAY: {
    title: 'Replay mode',
    detail: 'Recorded market data is being played back at high speed, so the demo works at any hour.',
  },
  LIVE: {
    title: 'Live mode',
    detail: 'Prices come from Yahoo Finance every minute and headlines from Indian news sites.',
  },
};
