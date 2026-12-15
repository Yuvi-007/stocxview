import { getStatus, getTickers } from '../api';
import { companyName, sector } from '../companies';
import Link from '../components/Link';
import { ChangeTag } from '../components/Pills';
import { direction, istDateTime, MODE_COPY, moodOf, rupees } from '../format';
import { companyPath, usePageTitle } from '../router';
import { usePoll } from '../usePoll';

function marketSentence(tickers) {
  if (tickers.length === 0) return "See how India's 20 biggest companies are doing today, and what the news says about them.";
  const up = tickers.filter((t) => direction(t.changePct) === 'up').length;
  const moods = tickers.map((t) => moodOf(t.sentimentLabel, t.sentimentScore, t.articleCount));
  const positive = moods.filter((m) => m === 'POSITIVE').length;
  const negative = moods.filter((m) => m === 'NEGATIVE').length;
  const who = tickers.length === 20 ? "India's 20 biggest companies" : `the ${tickers.length} companies we track`;
  let news = "and there's no news about them yet.";
  if (positive > negative) news = 'and the news about them leans positive.';
  else if (negative > positive) news = 'and the news about them leans negative.';
  else if (positive + negative > 0) news = 'and the news about them is mixed.';
  return `Right now, ${up} of ${who} are up today, ${news}`;
}

function Breadth({ tickers }) {
  const counts = { up: 0, flat: 0, down: 0 };
  tickers.forEach((t) => {
    counts[direction(t.changePct)] += 1;
  });
  const total = tickers.length || 1;
  return (
    <div className="mt-8 max-w-xl">
      <div className="flex h-2 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <span className="bg-rise" style={{ width: `${(counts.up / total) * 100}%` }} />
        <span className="bg-calm" style={{ width: `${(counts.flat / total) * 100}%` }} />
        <span className="bg-fall" style={{ width: `${(counts.down / total) * 100}%` }} />
      </div>
      <p className="mt-2 flex flex-wrap gap-x-5 text-sm text-ink-soft">
        <span><span className="font-semibold text-rise">{counts.up}</span> rising</span>
        {counts.flat > 0 && <span><span className="font-semibold text-ink">{counts.flat}</span> unchanged</span>}
        <span><span className="font-semibold text-fall">{counts.down}</span> falling</span>
        <span>since each day's first trade</span>
      </p>
    </div>
  );
}

function Movers({ title, rows, empty }) {
  return (
    <div>
      <h3 className="text-base font-semibold">{title}</h3>
      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-ink-soft">{empty}</p>
      ) : (
        <ul className="mt-2 divide-y divide-line">
          {rows.map((row) => (
            <li key={row.ticker}>
              <Link to={companyPath(row.ticker)} className="flex items-center justify-between gap-4 py-3 hover:text-ink-soft">
                <span className="min-w-0">
                  <span className="block truncate font-medium">{companyName(row.ticker)}</span>
                  <span className="block text-xs text-ink-faint">{sector(row.ticker)}</span>
                </span>
                <span className="flex items-center gap-3 text-sm">
                  <span className="hidden sm:inline">{rupees(row.price)}</span>
                  <ChangeTag value={row.changePct} />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const FEATURES = [
  { to: '/companies', title: 'Companies', text: 'Look up any of the 20 companies: its price today, how far it has moved, and what the news says.', fact: () => '20 companies tracked' },
  { to: '/news', title: 'News and mood', text: 'Read the latest headlines, each scored from negative to positive, including news about the market as a whole.', fact: (c) => `${c.news_events ?? 0} headlines scored so far` },
  { to: '/recap', title: 'Daily recap', text: 'See how each company closed the trading day, summed up automatically at 4:00 pm IST.', fact: (c) => `${c.daily_summaries ?? 0} company recaps saved` },
];

const STEPS = [
  { title: 'Collect', text: 'Share prices arrive every minute and headlines are gathered from Indian news sites.' },
  { title: 'Score', text: 'Each headline is matched to a company and given a mood score from −1 (negative) to +1 (positive).' },
  { title: 'Store', text: 'Everything is saved in a database. At 4:00 pm IST a scheduled job writes the daily recap.' },
  { title: 'Show', text: 'This site reads the latest data every 10 seconds and shows all times in Indian Standard Time.' },
];

export default function HomePage() {
  usePageTitle('');
  const tickers = usePoll('tickers', getTickers);
  const status = usePoll('status', getStatus);
  const rows = tickers.data ?? [];
  const counts = status.data?.counts ?? {};
  const mode = MODE_COPY[status.data?.mode];

  const sorted = rows.filter((r) => r.changePct !== null).sort((a, b) => b.changePct - a.changePct);
  const rising = sorted.filter((r) => direction(r.changePct) === 'up').slice(0, 3);
  const falling = sorted.filter((r) => direction(r.changePct) === 'down').reverse().slice(0, 3);

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6">
      <section className="py-12 sm:py-16">
        <h1 key={rows.length ? 'live' : 'idle'} className="settle max-w-4xl text-3xl leading-[1.15] font-semibold tracking-tight text-balance sm:text-5xl">
          {marketSentence(rows)}
        </h1>
        <p className="mt-5 max-w-2xl text-lg text-ink-soft">
          StocXView follows the Nifty 20, the twenty most valuable companies on India's National Stock Exchange. It shows how their share prices move
          during the day and whether the news about them sounds good or bad.
        </p>
        {rows.length > 0 && <Breadth tickers={rows} />}
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/companies" className="rounded-lg bg-ink px-5 py-3 font-medium text-chalk hover:bg-ink/85">
            Explore the 20 companies
          </Link>
          <Link to="/news" className="rounded-lg px-5 py-3 font-medium text-ink ring-1 ring-line hover:bg-paper">
            Read the latest headlines
          </Link>
        </div>
      </section>

      <section aria-labelledby="moves-title" className="rounded-2xl bg-paper p-5 ring-1 ring-line sm:p-7">
        <h2 id="moves-title" className="text-xl font-semibold">
          Biggest moves today
        </h2>
        {!tickers.loaded ? (
          <p className="mt-3 text-sm text-ink-soft">{tickers.error ? 'Prices will appear here once the data server is reachable.' : 'Loading prices…'}</p>
        ) : (
          <div className="mt-4 grid gap-8 md:grid-cols-2">
            <Movers title="Rising the most" rows={rising} empty="No company is up right now." />
            <Movers title="Falling the most" rows={falling} empty="No company is down right now." />
          </div>
        )}
      </section>

      <section aria-labelledby="explore-title" className="py-12">
        <h2 id="explore-title" className="text-xl font-semibold">
          What you can do here
        </h2>
        <ul className="mt-5 grid gap-4 md:grid-cols-3">
          {FEATURES.map((f) => (
            <li key={f.to}>
              <Link to={f.to} className="group block h-full border-t-2 border-ink pt-4">
                <span className="text-lg font-semibold group-hover:underline group-hover:decoration-saffron group-hover:decoration-2 group-hover:underline-offset-4">
                  {f.title}
                </span>
                <span className="mt-2 block text-ink-soft">{f.text}</span>
                {status.loaded && <span className="mt-3 block text-sm font-medium text-ink">{f.fact(counts)}</span>}
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="how-title" className="grid gap-8 border-t border-line py-12 lg:grid-cols-[1.4fr_1fr]">
        <div>
          <h2 id="how-title" className="text-xl font-semibold">
            How StocXView works
          </h2>
          <ol className="mt-5 grid gap-5 sm:grid-cols-2">
            {STEPS.map((step, i) => (
              <li key={step.title} className="flex gap-4">
                <span aria-hidden="true" className="flex size-8 shrink-0 items-center justify-center rounded-full bg-ink text-sm font-semibold text-chalk">
                  {i + 1}
                </span>
                <span>
                  <span className="block font-semibold">{step.title}</span>
                  <span className="block text-sm text-ink-soft">{step.text}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>

        <aside aria-labelledby="status-title" className="rounded-2xl bg-paper p-5 ring-1 ring-line">
          <h2 id="status-title" className="text-base font-semibold">
            System status
          </h2>
          {!status.loaded ? (
            <p className="mt-2 text-sm text-ink-soft">{status.error ? "The data server isn't answering yet." : 'Checking…'}</p>
          ) : (
            <>
              <p className="mt-2 text-sm">
                <span className="font-semibold">{mode?.title ?? 'Unknown mode'}.</span> <span className="text-ink-soft">{mode?.detail}</span>
              </p>
              <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                <div>
                  <dt className="text-ink-soft">Data server</dt>
                  <dd className="font-medium">{status.data.status === 'healthy' ? 'Working' : status.data.status}</dd>
                </div>
                <div>
                  <dt className="text-ink-soft">Database</dt>
                  <dd className="font-medium">{status.data.database === 'connected' ? 'Connected' : status.data.database}</dd>
                </div>
                <div>
                  <dt className="text-ink-soft">Price updates stored</dt>
                  <dd className="font-medium">{(counts.stock_prices ?? 0).toLocaleString('en-IN')}</dd>
                </div>
                <div>
                  <dt className="text-ink-soft">Mood windows</dt>
                  <dd className="font-medium">{(counts.sentiment_rollups ?? 0).toLocaleString('en-IN')}</dd>
                </div>
              </dl>
              <p className="mt-4 text-xs text-ink-faint">Checked {istDateTime(status.data.timestamp)}</p>
            </>
          )}
        </aside>
      </section>
    </div>
  );
}
