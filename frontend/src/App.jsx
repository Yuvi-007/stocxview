import ErrorBoundary from './components/ErrorBoundary';
import Link from './components/Link';
import NavBar, { OfflineBanner } from './components/NavBar';
import CompaniesPage from './pages/CompaniesPage';
import CompanyPage from './pages/CompanyPage';
import HomePage from './pages/HomePage';
import NewsPage from './pages/NewsPage';
import RecapPage from './pages/RecapPage';
import { useLocation, usePageTitle } from './router';

function NotFoundPage() {
  usePageTitle('Page not found');
  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <h1 className="text-3xl font-semibold tracking-tight">This page doesn't exist</h1>
      <p className="mt-2 text-ink-soft">The link may be mistyped or out of date.</p>
      <Link to="/" className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 font-medium text-chalk">
        Go to the home page
      </Link>
    </div>
  );
}

function decode(segment) {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}

function pageFor(path) {
  const clean = path.replace(/\/+$/, '') || '/';
  if (clean === '/') return <HomePage />;
  if (clean === '/companies') return <CompaniesPage />;
  if (clean === '/news') return <NewsPage />;
  if (clean === '/recap') return <RecapPage />;
  const match = clean.match(/^\/companies\/([^/]+)$/);
  if (match) {
    const ticker = decode(match[1]);
    return <CompanyPage key={ticker} ticker={ticker} />;
  }
  return <NotFoundPage />;
}

export default function App() {
  const { path } = useLocation();
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only rounded-lg bg-saffron px-4 py-2 font-medium text-ink focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10">
        Skip to content
      </a>
      <NavBar />
      <OfflineBanner />
      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <ErrorBoundary key={path} name="This page">
          {pageFor(path)}
        </ErrorBoundary>
      </main>
      <footer className="border-t border-line">
        <p className="mx-auto max-w-6xl px-4 py-6 text-xs text-ink-faint sm:px-6">
          All times are in Indian Standard Time. Data refreshes every 10 seconds. News mood is an automated estimate, not advice to buy or sell.
        </p>
      </footer>
    </div>
  );
}
