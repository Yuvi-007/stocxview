import {
  Area,
  CartesianGrid,
  ComposedChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { istDateTime, istTime, moodOf, MOODS, rupees, score } from '../format';

const RANGE_MS = { '1H': 3600e3, '3H': 3 * 3600e3, '1D': 24 * 3600e3 };
const TONE_COLOR = { up: '#0b7a5c', down: '#b42639', neutral: '#6b7385', none: '#8a91a1' };

function priceDomain(points) {
  const prices = points.map((p) => p.price);
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  const pad = Math.max((max - min) * 0.25, max * 0.003);
  return [Math.max(0, min - pad), max + pad];
}

function ChartTooltip({ active, payload }) {
  const item = active && payload?.[0]?.payload;
  if (!item) return null;
  if (item.headline) {
    const mood = moodOf(item.label, item.score, 1);
    return (
      <div className="max-w-72 rounded-lg bg-ink px-3 py-2 text-sm text-chalk shadow-lg">
        <p className="font-medium">{item.headline}</p>
        <p className="mt-1 text-chalk/70">
          {MOODS[mood].label} headline, score {score(item.score)}. {istDateTime(item.publishedAt)}
        </p>
      </div>
    );
  }
  return (
    <div className="rounded-lg bg-ink px-3 py-2 text-sm text-chalk shadow-lg">
      <p className="font-medium">{rupees(item.price)}</p>
      <p className="text-chalk/70">{istDateTime(item.timestamp)}</p>
    </div>
  );
}

function NewsMark({ cx, cy, payload }) {
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) return null;
  const tone = MOODS[moodOf(payload.label, payload.score, 1)].tone;
  return <circle cx={cx} cy={cy} r={6} fill={TONE_COLOR[tone]} stroke="#fff" strokeWidth={2} />;
}

export default function PriceChart({ points, news, range, trend }) {
  const first = points[0];
  const last = points[points.length - 1];
  const windowStart = last.time - RANGE_MS[range];
  const marks = news
    .map((n) => ({ ...n, time: Date.parse(n.publishedAt), y: n.score }))
    .filter((n) => Number.isFinite(n.time) && Number.isFinite(n.y) && n.time >= windowStart && n.time <= last.time + 15 * 60e3);

  const times = [...points.map((p) => p.time), ...marks.map((m) => m.time)];
  const span = Math.max(Math.max(...times) - Math.min(...times), 10 * 60e3);
  const xDomain = [Math.min(...times) - span * 0.04, Math.max(...times) + span * 0.04];
  const xTicks = [0, 1, 2, 3, 4].map((i) => Math.round((xDomain[0] + ((xDomain[1] - xDomain[0]) * (i + 0.5)) / 5) / 60e3) * 60e3);
  const color = TONE_COLOR[trend] ?? TONE_COLOR.neutral;
  const sparse = points.length < 12;

  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-soft">
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="h-0.5 w-5 rounded" style={{ background: color }} />
          Share price (left scale)
        </span>
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="flex gap-0.5">
            <span className="size-2 rounded-full bg-rise" />
            <span className="size-2 rounded-full bg-calm" />
            <span className="size-2 rounded-full bg-fall" />
          </span>
          A news headline, placed higher when it sounds more positive (right scale)
        </span>
      </figcaption>

      <div className="h-72 w-full sm:h-80" role="img" aria-label={`Price moved from ${rupees(first.price)} to ${rupees(last.price)} between ${istTime(first.timestamp)} and ${istTime(last.timestamp)} IST.`}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={points} margin={{ top: 8, right: 4, bottom: 0, left: 4 }}>
            <defs>
              <linearGradient id="price-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.18} />
                <stop offset="100%" stopColor={color} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#e4e6df" />
            <XAxis
              dataKey="time"
              type="number"
              scale="time"
              domain={xDomain}
              ticks={xTicks}
              tickFormatter={(t) => istTime(new Date(t).toISOString())}
              tick={{ fontSize: 12, fill: '#525b70' }}
              tickLine={false}
              axisLine={{ stroke: '#d9dcd3' }}
              minTickGap={40}
            />
            <YAxis
              yAxisId="price"
              domain={priceDomain(points)}
              tickFormatter={(v) => `₹${Math.round(v).toLocaleString('en-IN')}`}
              tick={{ fontSize: 12, fill: '#525b70' }}
              tickLine={false}
              axisLine={false}
              width={72}
            />
            <YAxis
              yAxisId="mood"
              orientation="right"
              domain={[-1, 1]}
              ticks={[-1, 0, 1]}
              tickFormatter={(v) => (v > 0 ? 'Positive' : v < 0 ? 'Negative' : 'Neutral')}
              tick={{ fontSize: 12, fill: '#8a91a1' }}
              tickLine={false}
              axisLine={false}
              width={64}
            />
            <ReferenceLine yAxisId="mood" y={0} stroke="#c9ccc3" strokeDasharray="4 4" />
            <Tooltip content={<ChartTooltip />} cursor={{ stroke: '#16203a', strokeOpacity: 0.2 }} />
            <Area
              yAxisId="price"
              dataKey="price"
              type={sparse ? 'linear' : 'monotone'}
              stroke={color}
              strokeWidth={2.5}
              fill="url(#price-fill)"
              dot={sparse ? { r: 4, fill: color, stroke: '#fff', strokeWidth: 2 } : false}
              activeDot={{ r: 5 }}
              isAnimationActive={false}
            />
            <Scatter yAxisId="mood" data={marks} dataKey="y" shape={<NewsMark />} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {sparse && (
        <p className="mt-2 text-xs text-ink-soft">
          Only {points.length} price {points.length === 1 ? 'update' : 'updates'} in this window, so the line connects them directly. It fills in as new
          prices arrive.
        </p>
      )}
    </figure>
  );
}
