import { Activity, Pause, Play, RefreshCw } from 'lucide-react';
import { formatIstTime } from '../utils/time';

export default function Header({
  isMock,
  lastUpdatedUtc,
  loading,
  autoRefresh,
  onToggleAutoRefresh,
  onRefresh,
}) {
  return (
    <header className="rounded-xl border border-slate-800 bg-slate-900 px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Activity className="h-6 w-6 text-emerald-400" />
          <div>
            <h1 className="text-lg font-bold tracking-tight text-slate-100">
              StocXView
            </h1>
            <p className="text-xs text-slate-400">
              Nifty 20 Real-Time Price &amp; News Sentiment • Last synced:{' '}
              <span className="text-slate-200">{formatIstTime(lastUpdatedUtc)}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full border px-3 py-1 text-xs font-semibold ${
              isMock
                ? 'border-amber-500/30 bg-amber-500/15 text-amber-300'
                : 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300'
            }`}
          >
            {isMock ? 'CONTRACT MOCK' : 'LIVE FASTAPI'}
          </span>

          <button
            type="button"
            onClick={onToggleAutoRefresh}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            {autoRefresh ? (
              <Pause className="h-3.5 w-3.5 text-amber-300" />
            ) : (
              <Play className="h-3.5 w-3.5 text-emerald-400" />
            )}
            {autoRefresh ? 'Auto 10s: ON' : 'Auto 10s: OFF'}
          </button>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>
    </header>
  );
}