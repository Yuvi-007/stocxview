import { getChart, getDailySummaries, getNews, getTickers } from '../api';
import { COMPANIES, companyName, displayCode, sector, shortName } from '../companies';
import Link from '../components/Link';
import NewsList from '../components/NewsList';
import Notice from '../components/Notice';
import { ChangeTag, MoodTag } from '../components/Pills';
import PriceChart from '../components/PriceChart';
import { calendarDate, compactNumber, direction, istDateTime, MOODS, moodFromScore, moodOf, rupees, score, signedPercent } from '../format';
import { navigate, useLocation, usePageTitle, withQuery } from '../router';
import { pollMessage, SLOW, useConnection, usePoll } from '../usePoll';

const RANGES = [
  { value: '1H', label: 'Last hour' },
  { value: '3H', label: 'Last 3 hours' },
  { value: '1D', label: 'Whole day' },
];

function storySentence(name, row, mood) {
  let move;
  const dir = direction(row?.changePct);
  if (!row || row.price === null) move = `${name} has no price recorded yet`;
  else if (row.tickCount < 2) move = `${name} has only one price so far today`;
  else if (dir === 'up') move = `${name} is up ${signedPercent(row.changePct).slice(1)} today`;
  else if (dir === 'down') move = `${name} is down ${signedPercent(row.changePct).slice(1)} today`;
  else move = `${name} is flat today`;

  const news = {
    POSITIVE: 'and the news about it sounds positive.',
    NEGATIVE: 'and the news about it sounds negative.',
    NEUTRAL: 'and the news about it is neutral.',
    NONE: "and there's no news about it yet.",
  }[mood];
  return `${move}, ${news}`;
}

function Stat({ label, children, note }) {
  return (
    <div>
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className="mt-1 text-lg font-medium">{children}</dd>
      {note && <dd className="text-xs text-ink-faint">{note}</dd>}
    </div>
  );
}

function ChartSection({ ticker, range, chart, news, trend, replay }) {
  const name = companyName(ticker);
  const points = chart.data?.points ?? [];
  const last = points[points.length - 1];
  const anchored = chart.data?.anchorMode === 'latest_data_anchor' && last;
  const setRange = (value) => navigate(withQuery(`/companies/${encodeURIComponent(ticker)}`, { range: value === '1D' ? '' : value }), { replace: true });

  let body;
  const message = pollMessage(chart, 'price history');
  if (message) body = <Notice>{message}</Notice>;
  else if (points.length === 0)
    body = (
      <Notice
        action={
          range !== '1D' && (
            <button type="button" onClick={() => setRange('1D')} className="rounded-lg bg-ink px-3 py-1.5 text-sm font-medium text-chalk">
              Show the whole day
            </button>
          )
        }
      >
        No prices were recorded for {name} in this window.
      </Notice>
    );
  else body = <PriceChart points={points} news={news} range={range} trend={trend} />;

  return (
    <section aria-labelledby="chart-title" className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="chart-title" className="text-lg font-semibold">
          Price and news over time
        </h2>
        <div role="group" aria-label="Time window" className="inline-flex rounded-lg bg-chalk p-1">
          {RANGES.map((r) => (
            <button
              key={r.value}
              type="button"
              aria-pressed={range === r.value}
              onClick={() => setRange(r.value)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                range === r.value ? 'bg-paper text-ink shadow-sm ring-1 ring-line' : 'text-ink-soft hover:text-ink'
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>
      {anchored && (
        <p className="mt-1 text-sm text-ink-soft">
          {replay ? 'In replay mode the clock follows the recorded data, not today. ' : "There's no newer data. "}
          This window ends at the most recent price on record, {istDateTime(last.timestamp)}.
        </p>
      )}
      <div className="mt-4">{body}</div>
    </section>
  );
}

function RecapPanel({ ticker, recap }) {
  const rows = (recap.data ?? []).slice(0, 5);
  return (
    <section aria-labelledby="company-recap-title" className="rounded-2xl bg-paper p-5 ring-1 ring-line">
      <h2 id="company-recap-title" className="text-lg font-semibold">
        Recent daily recaps
      </h2>
      <p className="mt-1 text-sm text-ink-soft">How {shortName(ticker)} closed each trading day, saved at 4:00 pm IST.</p>
      {pollMessage(recap, 'recaps') ? (
        <p className="mt-4 text-sm text-ink-soft">{pollMessage(recap, 'recaps')}</p>
      ) : rows.length === 0 ? (
        <p className="mt-4 text-sm text-ink-soft">No recap for {shortName(ticker)} yet. It appears after the next 4:00 pm IST job runs.</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {rows.map((r) => {
            const mood = r.articleCount > 0 ? moodFromScore(r.avgSentiment) : 'NONE';
            return (
              <li key={r.date} className="py-3 text-sm">
                <div className="flex items-center justify-between gap-3">
                  <span className="font-medium">{calendarDate(r.date)}</span>
                  <ChangeTag value={r.changePct} />
                </div>
                <div className="mt-1 flex items-center justify-between gap-3 text-ink-soft">
                  <span>
                    {rupees(r.open)} to {rupees(r.close)}
                  </span>
                  <MoodTag mood={mood} />
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <Link to="/recap" className="mt-4 inline-block text-sm font-medium underline decoration-saffron decoration-2 underline-offset-4">
        See the full daily recap
      </Link>
    </section>
  );
}

export default function CompanyPage({ ticker }) {
  const { query } = useLocation();
  const { mode } = useConnection();
  const range = RANGES.some((r) => r.value === query.get('range')) ? query.get('range') : '1D';
  const name = companyName(ticker);
  usePageTitle(name);

  const tickers = usePoll('tickers', getTickers);
  const row = tickers.data?.find((t) => t.ticker === ticker);
  const known = Boolean(COMPANIES[ticker]) || Boolean(row);

  const chart = usePoll(known ? `chart:${ticker}:${range}` : null, () => getChart(ticker, range));
  const news = usePoll(known ? `news:${ticker}` : null, () => getNews({ ticker, limit: 50 }));
  const recap = usePoll(known ? `recap:${ticker}` : null, () => getDailySummaries({ ticker, limit: 10 }), SLOW);

  if (!known && tickers.loaded) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight">We don't track "{ticker}"</h1>
        <p className="mt-2 text-ink-soft">StocXView follows the 20 companies in the Nifty 20. Pick one from the list.</p>
        <Link to="/companies" className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 font-medium text-chalk">
          See all companies
        </Link>
      </div>
    );
  }

  const articles = news.data ?? [];
  let moodScore = row?.sentimentScore ?? null;
  let moodCount = row?.articleCount ?? 0;
  let mood = moodOf(row?.sentimentLabel, moodScore, moodCount);
  const scored = articles.filter((a) => a.score !== null);
  if (mood === 'NONE' && scored.length > 0) {
    moodScore = scored.reduce((sum, a) => sum + a.score, 0) / scored.length;
    moodCount = scored.length;
    mood = moodFromScore(moodScore);
  }
  let headline = storySentence(name, row, mood);
  if (!row && !tickers.loaded) headline = tickers.error ? `Waiting for the data server to share prices and news for ${name}.` : `Loading ${name}…`;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <Link to="/companies" className="text-sm font-medium text-ink-soft hover:text-ink">
        <span aria-hidden="true">‹ </span>All companies
      </Link>

      <div className="mt-4 rounded-2xl bg-paper p-5 ring-1 ring-line sm:p-8">
        <p className="text-sm text-ink-soft">
          {sector(ticker)} <span className="text-ink-faint">({displayCode(ticker)} on the National Stock Exchange)</span>
        </p>
        <h1 key={ticker} className="settle mt-2 max-w-3xl text-2xl leading-tight font-semibold tracking-tight text-balance sm:text-4xl">
          {headline}
        </h1>

        <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-4 border-y border-line py-4 sm:grid-cols-4">
          <Stat label="Latest share price" note={row?.timestamp ? istDateTime(row.timestamp) : null}>
            {rupees(row?.price)}
          </Stat>
          <Stat label="Move since first trade" note={row ? `${row.tickCount} price ${row.tickCount === 1 ? 'update' : 'updates'} today` : null}>
            <ChangeTag value={row?.changePct ?? null} size="lg" />
          </Stat>
          <Stat
            label="News mood"
            note={
              mood === 'NONE'
                ? 'No headlines mention it yet'
                : `Average score ${score(moodScore)} from ${moodCount} ${moodCount === 1 ? 'headline' : 'headlines'}`
            }
          >
            <MoodTag mood={mood}>{MOODS[mood].label}</MoodTag>
          </Stat>
          <Stat label="Shares traded" note="In the latest update">
            {compactNumber(row?.volume)}
          </Stat>
        </dl>

        <ChartSection ticker={ticker} range={range} chart={chart} news={articles} trend={direction(row?.changePct)} replay={mode === 'REPLAY'} />
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-labelledby="company-news-title">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 id="company-news-title" className="text-xl font-semibold">
              Headlines about {shortName(ticker)}
            </h2>
            <Link to="/news" className="text-sm font-medium underline decoration-saffron decoration-2 underline-offset-4">
              All headlines
            </Link>
          </div>
          <div className="mt-3">
            {pollMessage(news, 'headlines') ? (
              <Notice>{pollMessage(news, 'headlines')}</Notice>
            ) : articles.length === 0 ? (
              <Notice>No headlines about {shortName(ticker)} yet. They appear here a few seconds after news sites publish them.</Notice>
            ) : (
              <NewsList articles={articles} showCompany={false} />
            )}
          </div>
        </section>
        <RecapPanel ticker={ticker} recap={recap} />
      </div>
    </div>
  );
}
