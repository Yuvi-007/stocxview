import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatIstShortTime, formatIstTime } from '../utils/time';

function buildChartData(history) {
  const prices = history?.prices || [];
  const rollups = history?.rollups || [];

  return prices.map((pt) => {
    const ptMs = new Date(pt.timestamp).getTime();
    const matchedRollup = rollups.find((r) => {
      const startMs = new Date(r.window_start).getTime();
      const endMs = new Date(r.window_end).getTime();
      return ptMs >= startMs && ptMs <= endMs;
    });

    const fallbackRollup = rollups[rollups.length - 1];
    const sentiment = matchedRollup
      ? matchedRollup.avg_sentiment
      : fallbackRollup?.avg_sentiment ?? 0;

    return {
      timestamp: pt.timestamp,
      timeLabel: formatIstShortTime(pt.timestamp),
      price: Number(pt.price),
      sentiment: Number(sentiment),
    };
  });
}

export default function PriceSentimentChart({ ticker, history, loading }) {
  const chartData = buildChartData(history);

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Price vs Sentiment — <span className="text-emerald-400">{ticker || '--'}</span>
          </h2>
          <p className="text-xs text-slate-400">
            Left axis: Price (₹) • Right axis: 15-min VADER Sentiment (-1 to +1) • Time in IST
          </p>
        </div>
      </div>

      {loading && chartData.length === 0 ? (
        <div className="flex h-72 items-center justify-center text-xs text-slate-400">
          Loading chart data...
        </div>
      ) : chartData.length === 0 ? (
        <div className="flex h-72 items-center justify-center text-xs text-slate-400">
          No price history available for {ticker}.
        </div>
      ) : (
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="timeLabel"
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
              />
              <YAxis
                yAxisId="price"
                domain={['auto', 'auto']}
                stroke="#34d399"
                tick={{ fontSize: 11 }}
                tickFormatter={(v) => `₹${v}`}
              />
              <YAxis
                yAxisId="sentiment"
                orientation="right"
                domain={[-1, 1]}
                stroke="#38bdf8"
                tick={{ fontSize: 11 }}
              />
              <ReferenceLine yAxisId="sentiment" y={0} stroke="#475569" strokeDasharray="3 3" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '0.5rem',
                  fontSize: '12px',
                }}
                labelFormatter={(_, payload) =>
                  payload?.[0]?.payload?.timestamp
                    ? formatIstTime(payload[0].payload.timestamp)
                    : '--'
                }
                formatter={(value, name) =>
                  name === 'Price (₹)'
                    ? [`₹${Number(value).toFixed(2)}`, name]
                    : [Number(value).toFixed(2), name]
                }
              />
              <Bar
                yAxisId="sentiment"
                dataKey="sentiment"
                name="Sentiment"
                fill="#38bdf8"
                fillOpacity={0.35}
                barSize={14}
              />
              <Line
                yAxisId="price"
                type="monotone"
                dataKey="price"
                name="Price (₹)"
                stroke="#34d399"
                strokeWidth={2}
                dot={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}