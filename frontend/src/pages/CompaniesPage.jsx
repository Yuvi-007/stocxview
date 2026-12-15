import { useState } from 'react';
import { Search } from 'lucide-react';
import { getTickers } from '../api';
import { companyName, displayCode, matchesSearch, sector } from '../companies';
import Link from '../components/Link';
import Notice from '../components/Notice';
import { ChangeTag, MoodDot } from '../components/Pills';
import { MOODS, moodOf, rupees } from '../format';
import { companyPath, navigate, useLocation, usePageTitle, withQuery } from '../router';
import { pollMessage, usePoll } from '../usePoll';

const SORTS = {
  name: { label: 'Name', compare: (a, b) => companyName(a.ticker).localeCompare(companyName(b.ticker)) },
  gain: { label: 'Biggest rise', compare: (a, b) => (b.changePct ?? -Infinity) - (a.changePct ?? -Infinity) },
  fall: { label: 'Biggest fall', compare: (a, b) => (a.changePct ?? Infinity) - (b.changePct ?? Infinity) },
  news: { label: 'Most news', compare: (a, b) => b.articleCount - a.articleCount },
};

function CompanyRow({ row }) {
  const mood = moodOf(row.sentimentLabel, row.sentimentScore, row.articleCount);
  const moodText = mood === 'NONE' ? 'No news yet' : `${MOODS[mood].label} news, ${row.articleCount} ${row.articleCount === 1 ? 'headline' : 'headlines'}`;
  return (
    <li>
      <Link
        to={companyPath(row.ticker)}
        className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 px-4 py-3.5 transition-colors hover:bg-chalk sm:grid-cols-[minmax(0,1.6fr)_8rem_7rem_minmax(0,1.3fr)] sm:px-5"
      >
        <span className="min-w-0">
          <span className="block truncate font-semibold">{companyName(row.ticker)}</span>
          <span className="block truncate text-xs text-ink-faint">
            {sector(row.ticker)}, {displayCode(row.ticker)}
          </span>
        </span>
        <span className="text-right font-medium">{rupees(row.price)}</span>
        <span className="sm:text-right">
          <ChangeTag value={row.changePct} />
        </span>
        <span className="inline-flex items-center justify-end gap-2 text-sm text-ink-soft sm:justify-start">
          <MoodDot mood={mood} />
          {moodText}
        </span>
      </Link>
    </li>
  );
}

export default function CompaniesPage() {
  usePageTitle('Companies');
  const { query: params } = useLocation();
  const [query, setQuery] = useState('');
  const sort = SORTS[params.get('sort')] ? params.get('sort') : 'name';
  const tickers = usePoll('tickers', getTickers);
  const rows = (tickers.data ?? []).filter((r) => matchesSearch(r.ticker, query)).sort(SORTS[sort].compare);

  let message = pollMessage(tickers, 'company prices');
  if (!message && tickers.data.length === 0) message = 'No prices have been recorded yet. Start the price feed or load the sample data, and companies will appear here.';
  else if (!message && rows.length === 0) message = `No company matches "${query}". Try a name like Infosys or a nickname like Jio.`;

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">The Nifty 20 companies</h1>
      <p className="mt-2 max-w-2xl text-ink-soft">
        The Nifty 20 are the twenty most valuable companies listed in India. Pick one to see its price over the day and the headlines about it.
      </p>

      <div className="mt-8 flex flex-wrap items-end justify-between gap-4">
        <label className="relative block w-full max-w-sm">
          <span className="sr-only">Search companies</span>
          <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-faint" />
          <input
            type="search"
            name="company-search"
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by name, nickname or sector, like Jio"
            className="w-full rounded-lg bg-paper py-2.5 pr-3 pl-9 ring-1 ring-line placeholder:text-ink-faint focus:outline-none focus-visible:ring-2 focus-visible:ring-saffron"
          />
        </label>
        <div role="group" aria-label="Sort companies" className="flex flex-wrap items-center gap-1 text-sm">
          <span className="mr-1 text-ink-soft">Sort by</span>
          {Object.entries(SORTS).map(([key, option]) => (
            <button
              key={key}
              type="button"
              aria-pressed={sort === key}
              onClick={() => navigate(withQuery('/companies', { sort: key === 'name' ? '' : key }), { replace: true })}
              className={`rounded-full px-3 py-1 font-medium ${sort === key ? 'bg-ink text-chalk' : 'text-ink-soft ring-1 ring-line hover:bg-paper hover:text-ink'}`}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-5">
        {message ? (
          <Notice>{message}</Notice>
        ) : (
          <div className="overflow-hidden rounded-2xl bg-paper ring-1 ring-line">
            <div aria-hidden="true" className="hidden grid-cols-[minmax(0,1.6fr)_8rem_7rem_minmax(0,1.3fr)] gap-x-4 border-b border-line px-5 py-2.5 text-xs font-medium text-ink-soft sm:grid">
              <span>Company</span>
              <span className="text-right">Latest price</span>
              <span className="text-right">Move today</span>
              <span>News mood</span>
            </div>
            <ul className="divide-y divide-line/70">
              {rows.map((row) => (
                <CompanyRow key={row.ticker} row={row} />
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
