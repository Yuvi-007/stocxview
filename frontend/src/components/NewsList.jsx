import { ExternalLink } from 'lucide-react';
import { MARKET_GENERAL, shortName } from '../companies';
import { istDateTime, MOODS, moodOf, score } from '../format';
import { companyPath } from '../router';
import Link from './Link';
import { MoodTag } from './Pills';

function About({ ticker, showCompany }) {
  if (!showCompany) return null;
  if (ticker === MARKET_GENERAL) {
    return <span title="Not about one company, but the market as a whole"> About the whole market.</span>;
  }
  return (
    <>
      {' '}
      About{' '}
      <Link to={companyPath(ticker)} className="font-medium text-ink underline decoration-line decoration-2 underline-offset-4 hover:decoration-saffron">
        {shortName(ticker)}
      </Link>
      .
    </>
  );
}

export default function NewsList({ articles, showCompany = true }) {
  return (
    <ul className="divide-y divide-line">
      {articles.map((item) => {
        const mood = moodOf(item.label, item.score, 1);
        return (
          <li key={item.id} className="grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[1fr_auto]">
            <div className="min-w-0">
              {item.url ? (
                <a href={item.url} target="_blank" rel="noreferrer noopener" className="text-[15px] leading-snug font-medium text-ink hover:underline">
                  {item.headline}
                  <ExternalLink aria-label="(opens in a new tab)" className="ml-1.5 inline size-3.5 align-baseline text-ink-faint" />
                </a>
              ) : (
                <span className="text-[15px] leading-snug font-medium text-ink">{item.headline}</span>
              )}
              <p className="mt-1 text-sm text-ink-soft">
                {item.source}, {istDateTime(item.publishedAt)}.
                <About ticker={item.ticker} showCompany={showCompany} />
              </p>
            </div>
            <div className="sm:text-right">
              <MoodTag mood={mood}>
                {MOODS[mood].label} {score(item.score)}
              </MoodTag>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
