import { MOODS, direction, signedPercent } from '../format';

const TONE = {
  up: 'bg-rise-tint text-rise',
  down: 'bg-fall-tint text-fall',
  neutral: 'bg-calm-tint text-ink-soft',
  none: 'bg-transparent text-ink-faint ring-1 ring-inset ring-line',
  flat: 'bg-calm-tint text-ink-soft',
};

const DOT = {
  up: 'bg-rise',
  down: 'bg-fall',
  neutral: 'bg-calm',
  none: 'border border-ink-faint bg-transparent',
};

export function MoodDot({ mood }) {
  const tone = MOODS[mood]?.tone ?? 'none';
  return <span aria-hidden="true" className={`inline-block size-2 shrink-0 rounded-full ${DOT[tone]}`} />;
}

export function MoodTag({ mood, children }) {
  const info = MOODS[mood] ?? MOODS.NONE;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${TONE[info.tone]}`}>
      <MoodDot mood={mood} />
      {children ?? info.label}
    </span>
  );
}

export function ChangeTag({ value, size = 'sm' }) {
  const dir = direction(value);
  const arrow = dir === 'up' ? '▲' : dir === 'down' ? '▼' : '';
  const text = value === null || value === undefined ? 'No change data' : signedPercent(value);
  const sizing = size === 'lg' ? 'px-3 py-1 text-base' : 'px-2 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center gap-1 rounded-md font-medium whitespace-nowrap ${sizing} ${TONE[dir]}`}>
      {arrow && <span aria-hidden="true" className="text-[0.7em]">{arrow}</span>}
      {text}
    </span>
  );
}
