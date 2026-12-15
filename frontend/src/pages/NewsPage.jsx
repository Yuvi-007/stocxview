import { getNews } from '../api';
import { COMPANIES, companyName, MARKET_GENERAL } from '../companies';
import NewsList from '../components/NewsList';
import Notice from '../components/Notice';
import { MOODS } from '../format';
import { navigate, useLocation, usePageTitle, withQuery } from '../router';
import { pollMessage, usePoll } from '../usePoll';

const MOOD_FILTERS = ['', 'POSITIVE', 'NEUTRAL', 'NEGATIVE'];

const COMPANY_OPTIONS = Object.keys(COMPANIES).sort((a, b) => companyName(a).localeCompare(companyName(b)));

export default function NewsPage() {
  usePageTitle('News and mood');
  const { query } = useLocation();
  const company = query.get('company') ?? '';
  const mood = MOOD_FILTERS.includes(query.get('mood')) ? query.get('mood') : '';
  const news = usePoll(`feed:${company}:${mood}`, () => getNews({ ticker: company, sentiment: mood, limit: 50 }));
  const articles = news.data ?? [];

  const setFilter = (patch) => navigate(withQuery('/news', { company, mood, ...patch }), { replace: true });

  const about = company === MARKET_GENERAL ? 'the whole market' : company ? companyName(company) : '';
  const moodWord = mood ? `${MOODS[mood].label.toLowerCase()} ` : '';
  let message = pollMessage(news, 'headlines');
  if (!message && articles.length === 0) {
    message = about ? `No ${moodWord}headlines about ${about} yet.` : `No ${moodWord}headlines yet. They appear here a few seconds after news sites publish them.`;
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">News and mood</h1>
      <p className="mt-2 max-w-2xl text-ink-soft">
        Every headline is matched to a company and scored from −1 (sounds negative) to +1 (sounds positive) by a word-based tool called VADER.
        Headlines that aren't about one company are marked as about the whole market.
      </p>

      <div className="mt-8 flex flex-wrap items-end gap-x-6 gap-y-4 border-b border-line pb-5">
        <label className="grid gap-1.5 text-sm">
          <span className="font-medium">Whose news</span>
          <select
            name="company"
            autoComplete="off"
            value={company}
            onChange={(e) => setFilter({ company: e.target.value })}
            className="min-w-60 rounded-lg bg-paper px-3 py-2.5 ring-1 ring-line focus:outline-none focus-visible:ring-2 focus-visible:ring-saffron"
          >
            <option value="">All companies and the market</option>
            <option value={MARKET_GENERAL}>The whole market only</option>
            <optgroup label="One company">
              {COMPANY_OPTIONS.map((ticker) => (
                <option key={ticker} value={ticker}>
                  {companyName(ticker)}
                </option>
              ))}
            </optgroup>
          </select>
        </label>

        <div className="grid gap-1.5 text-sm">
          <span id="mood-label" className="font-medium">
            Mood
          </span>
          <div role="group" aria-labelledby="mood-label" className="flex flex-wrap gap-1">
            {MOOD_FILTERS.map((value) => (
              <button
                key={value || 'all'}
                type="button"
                aria-pressed={mood === value}
                onClick={() => setFilter({ mood: value })}
                className={`rounded-full px-3.5 py-2 font-medium ${mood === value ? 'bg-ink text-chalk' : 'text-ink-soft ring-1 ring-line hover:bg-paper hover:text-ink'}`}
              >
                {value ? MOODS[value].label : 'All moods'}
              </button>
            ))}
          </div>
        </div>

        {news.loaded && articles.length > 0 && (
          <p className="text-sm text-ink-soft sm:ml-auto">
            Showing {articles.length} {articles.length === 1 ? 'headline' : 'headlines'}, newest first
          </p>
        )}
      </div>

      <div className="mt-2">
        {message ? (
          <div className="mt-4">
            <Notice
              action={
                (company || mood) &&
                news.loaded && (
                  <button
                    type="button"
                    onClick={() => navigate('/news', { replace: true })}
                    className="font-medium text-ink underline decoration-saffron decoration-2 underline-offset-4"
                  >
                    Show all headlines
                  </button>
                )
              }
            >
              {message}
            </Notice>
          </div>
        ) : (
          <NewsList articles={articles} showCompany={company === ''} />
        )}
      </div>
    </div>
  );
}
