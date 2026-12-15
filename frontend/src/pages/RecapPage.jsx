import { getDailySummaries } from '../api';
import { companyName } from '../companies';
import Link from '../components/Link';
import Notice from '../components/Notice';
import { ChangeTag, MoodTag } from '../components/Pills';
import { calendarDate, moodFromScore, MOODS, rupees, score } from '../format';
import { companyPath, usePageTitle } from '../router';
import { pollMessage, SLOW, usePoll } from '../usePoll';

function groupByDate(rows) {
  const groups = new Map();
  rows.forEach((row) => {
    const key = row.date ?? 'Unknown day';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  });
  return [...groups.entries()].sort(([a], [b]) => b.localeCompare(a));
}

function DayTable({ date, rows }) {
  const sorted = [...rows].sort((a, b) => (b.changePct ?? 0) - (a.changePct ?? 0));
  return (
    <section aria-label={`Recap for ${calendarDate(date)}`} className="mt-8">
      <h2 className="text-xl font-semibold">{calendarDate(date)}</h2>
      <p className="mt-1 text-sm text-ink-soft">
        {rows.length} {rows.length === 1 ? 'company' : 'companies'} summed up for this day.
      </p>
      <div className="mt-3 overflow-x-auto rounded-2xl bg-paper ring-1 ring-line">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="border-b border-line text-xs text-ink-soft">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">Company</th>
              <th scope="col" className="px-4 py-3 text-right font-medium">Opened at</th>
              <th scope="col" className="px-4 py-3 text-right font-medium">Closed at</th>
              <th scope="col" className="px-4 py-3 text-right font-medium">Day's move</th>
              <th scope="col" className="px-4 py-3 font-medium">News mood that day</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line/70">
            {sorted.map((s) => {
              const mood = s.articleCount > 0 ? moodFromScore(s.avgSentiment) : 'NONE';
              return (
                <tr key={s.ticker} className="hover:bg-chalk/60">
                  <th scope="row" className="px-4 py-3 font-normal">
                    <Link to={companyPath(s.ticker)} className="font-semibold hover:underline hover:decoration-saffron hover:decoration-2 hover:underline-offset-4">
                      {companyName(s.ticker)}
                    </Link>
                  </th>
                  <td className="px-4 py-3 text-right">{rupees(s.open)}</td>
                  <td className="px-4 py-3 text-right font-medium">{rupees(s.close)}</td>
                  <td className="px-4 py-3 text-right">
                    <ChangeTag value={s.changePct} />
                  </td>
                  <td className="px-4 py-3">
                    <MoodTag mood={mood}>
                      {MOODS[mood].label}
                      {mood !== 'NONE' && ` ${score(s.avgSentiment)}, ${s.articleCount} ${s.articleCount === 1 ? 'headline' : 'headlines'}`}
                    </MoodTag>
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

export default function RecapPage() {
  usePageTitle('Daily recap');
  const recap = usePoll('recap:all', () => getDailySummaries({ limit: 50 }), SLOW);
  const days = groupByDate(recap.data ?? []);

  let message = pollMessage(recap, 'the daily recap');
  if (!message && days.length === 0) message = 'No recap yet. It appears after the 4:00 pm IST job runs, or as soon as someone starts the job by hand in Airflow.';

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">Daily recap</h1>
      <div className="mt-2 grid max-w-3xl gap-2 text-ink-soft">
        <p>
          The stock market in India closes at 3:30 pm. Every weekday at 4:00 pm IST, a scheduled job (run by a tool called Airflow) looks back over
          the day and writes one summary per company: the opening price, the closing price, how much it moved, and the average mood of its
          headlines.
        </p>
        <p>The recap only covers companies that had data that day, so some days list fewer than 20.</p>
      </div>

      {message ? (
        <div className="mt-8">
          <Notice>{message}</Notice>
        </div>
      ) : (
        days.map(([date, rows]) => <DayTable key={date} date={date} rows={rows} />)
      )}
    </div>
  );
}
