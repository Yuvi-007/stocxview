import { ExternalLink, Newspaper } from 'lucide-react';
import { formatIstDateTime } from '../utils/time';

function badgeStyle(label) {
  if (label === 'BULLISH') return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
  if (label === 'BEARISH') return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
  return 'bg-slate-700/60 text-slate-300 border-slate-600';
}

export default function NewsFeed({ news, selectedTicker, showAll, onToggleShowAll }) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Newspaper className="h-4 w-4 text-sky-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            News Sentiment {showAll ? '(All Nifty 20)' : `(${selectedTicker || '--'})`}
          </h2>
        </div>

        <button
          type="button"
          onClick={onToggleShowAll}
          className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          {showAll ? `Filter: ${selectedTicker}` : 'Show All News'}
        </button>
      </div>

      {news.length === 0 ? (
        <div className="flex h-48 items-center justify-center text-xs text-slate-400">
          No news headlines found for this filter.
        </div>
      ) : (
        <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
          {news.map((item, idx) => {
            const score = Number(item.sentiment_score ?? 0);
            return (
              <article
                key={item.id || `${item.ticker}-${idx}`}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <a
                    href={item.url || '#'}
                    target="_blank"
                    rel="noreferrer"
                    className="group inline-flex items-start gap-1 text-xs font-medium text-slate-100 hover:text-emerald-300"
                  >
                    <span>{item.headline}</span>
                    {item.url && (
                      <ExternalLink className="mt-0.5 h-3 w-3 shrink-0 text-slate-500 group-hover:text-emerald-300" />
                    )}
                  </a>
                  <span
                    className={`shrink-0 rounded border px-2 py-0.5 text-[10px] font-semibold ${badgeStyle(
                      item.sentiment_label
                    )}`}
                  >
                    {item.sentiment_label} ({score.toFixed(2)})
                  </span>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-slate-200">
                    {item.ticker}
                  </span>
                  <span>{item.source || 'Unknown source'}</span>
                  <span>•</span>
                  <span>{formatIstDateTime(item.published_at)}</span>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}