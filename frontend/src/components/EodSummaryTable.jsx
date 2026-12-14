import { CalendarDays } from 'lucide-react';

function sentimentColor(score) {
  if (score >= 0.05) return 'text-emerald-400';
  if (score <= -0.05) return 'text-rose-400';
  return 'text-slate-300';
}

export default function EodSummaryTable({ rows, selectedTicker, onSelectTicker }) {
  const tradeDate = rows[0]?.trade_date || '--';

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <CalendarDays className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            End-of-Day Summary (Airflow Batch)
          </h2>
        </div>
        <span className="text-xs text-slate-400">
          Trade Date: <span className="font-mono text-slate-200">{tradeDate}</span>
        </span>
      </div>

      {rows.length === 0 ? (
        <div className="flex h-28 items-center justify-center text-xs text-slate-400">
          No EOD batch summary records found yet.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400">
              <tr>
                <th className="px-3 py-2 font-medium">Ticker</th>
                <th className="px-3 py-2 font-medium text-right">Open (₹)</th>
                <th className="px-3 py-2 font-medium text-right">High (₹)</th>
                <th className="px-3 py-2 font-medium text-right">Low (₹)</th>
                <th className="px-3 py-2 font-medium text-right">Close (₹)</th>
                <th className="px-3 py-2 font-medium text-right">Volume</th>
                <th className="px-3 py-2 font-medium text-right">Avg Sentiment</th>
                <th className="px-3 py-2 font-medium text-right">Articles</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {rows.map((row) => {
                const isSelected = row.ticker === selectedTicker;
                const avg = Number(row.avg_sentiment ?? 0);
                return (
                  <tr
                    key={`${row.ticker}-${row.trade_date}`}
                    onClick={() => onSelectTicker?.(row.ticker)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? 'bg-emerald-500/10' : 'hover:bg-slate-800/60'
                    }`}
                  >
                    <td className="px-3 py-2 font-semibold text-slate-100">{row.ticker}</td>
                    <td className="px-3 py-2 text-right font-mono text-slate-300">
                      {Number(row.open_price ?? 0).toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-emerald-300">
                      {Number(row.high_price ?? 0).toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-rose-300">
                      {Number(row.low_price ?? 0).toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono font-semibold text-slate-100">
                      {Number(row.close_price ?? 0).toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-slate-300">
                      {Number(row.total_volume ?? 0).toLocaleString('en-IN')}
                    </td>
                    <td className={`px-3 py-2 text-right font-mono font-semibold ${sentimentColor(avg)}`}>
                      {avg.toFixed(2)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono text-slate-300">
                      {row.article_count ?? 0}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}