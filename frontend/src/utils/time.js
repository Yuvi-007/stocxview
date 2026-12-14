const IST_TZ = 'Asia/Kolkata';

function parseUtcDate(utcIso) {
  if (!utcIso) return null;
  const normalized =
    utcIso.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(utcIso)
      ? utcIso
      : `${utcIso}Z`;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatIstTime(utcIso) {
  const date = parseUtcDate(utcIso);
  if (!date) return '--';
  return `${new Intl.DateTimeFormat('en-IN', {
    timeZone: IST_TZ,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  }).format(date)} IST`;
}

export function formatIstShortTime(utcIso) {
  const date = parseUtcDate(utcIso);
  if (!date) return '--';
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: IST_TZ,
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date);
}

export function formatIstDateTime(utcIso) {
  const date = parseUtcDate(utcIso);
  if (!date) return '--';
  return `${new Intl.DateTimeFormat('en-IN', {
    timeZone: IST_TZ,
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  }).format(date)} IST`;
}