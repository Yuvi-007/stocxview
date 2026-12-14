import { useState } from 'react';
import { Search, TrendingDown, TrendingUp } from 'lucide-react';

function badgeStyle(label) {
  if (label === 'BULLISH') return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
  if (label === 'BEARISH') return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
  return 'bg-slate-700/60 text-slate-300 border-slate-600';
}

export default function StockTable({ stocks, selectedTicker, onSelectTicker }) {
  const [query, setQuery] = useState('');

  const filtered = stocks.filter((s) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      s.ticker.toLowerCase().includes(q) ||
      (s.company_name || '').toLowerCase().includes(q) ||
      (s.sector || '').toLowerCase().includes(q)
    );
  });

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Nifty 20 Watchlist ({filtered.length})
        </h2>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter ticker or sector..."
            className="rounded-lg border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="max-h-96 overflow-y-auto rounded-lg border border-slate-800">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-slate-950 text-slate-400">
            <tr>
              <th className="px-3 py-2 font-medium">Ticker</th>
              <th className="px-3 py-2 font-medium text-right">Price (₹)</th>
              <th className="px-3 py-2 font-medium text-right">Change</th>
              <th className="px-3 py-2 font-medium text-right">Sentiment</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {filtered.map((stock) => {
              const isSelected = stock.ticker === selectedTicker;
              const change = Number(stock.change_pct ?? 0);
              const price = Number(stock.price ?? 0);
              const score = Number(stock.sentiment_score ?? 0);

              return (
                <tr
                  key={stock.ticker}
                  onClick={() => onSelectTicker(stock.ticker)}
                  className={`cursor-pointer transition-colors ${
                    isSelected ? 'bg-emerald-500/10' : 'hover:bg-slate-800/60'
                  }`}
                >
                  <td className="px-3 py-2.5">
                    <div className="font-semibold text-slate-100">{stock.ticker}</div>
                    <div className="text-[11px] text-slate-400">
                      {stock.company_name} • {stock.sector}
                    </div>
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-slate-100">
                    ₹{price.toFixed(2)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono">
                    <span
                      className={`inline-flex items-center gap-0.5 ${
                        change >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {change >= 0 ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : (
                        <TrendingDown className="h-3 w-3" />
                      )}
                      {change >= 0 ? '+' : ''}
                      {change.toFixed(2)}%
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <span
                      className={`inline-block rounded border px-2 py-0.5 text-[11px] font-semibold ${badgeStyle(
                        stock.sentiment_label
                      )}`}
                    >
                      {stock.sentiment_label} ({score.toFixed(2)})
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}