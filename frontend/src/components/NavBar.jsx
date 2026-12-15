import { API_BASE_URL } from '../api';
import { MODE_COPY } from '../format';
import { useLocation } from '../router';
import { useConnection } from '../usePoll';
import Link from './Link';

const LINKS = [
  { to: '/', label: 'Home' },
  { to: '/companies', label: 'Companies' },
  { to: '/news', label: 'News' },
  { to: '/recap', label: 'Daily recap' },
];

function isActive(path, to) {
  return to === '/' ? path === '/' : path === to || path.startsWith(`${to}/`);
}

function ConnectionChip() {
  const { online, mode } = useConnection();
  if (!online) {
    return (
      <span className="inline-flex items-center gap-2 text-sm font-medium text-[#f9a8b2]">
        <span aria-hidden="true" className="size-2 rounded-full bg-[#f06b7c]" />
        Not connected
      </span>
    );
  }
  const copy = MODE_COPY[mode];
  return (
    <span className="inline-flex items-center gap-2 text-sm font-medium text-chalk" title={copy?.detail}>
      <span aria-hidden="true" className="relative flex size-2">
        <span className="absolute inline-flex size-full animate-ping rounded-full bg-saffron opacity-60 motion-reduce:hidden" />
        <span className="relative inline-flex size-2 rounded-full bg-saffron" />
      </span>
      {copy?.title ?? 'Connected'}
    </span>
  );
}

export function OfflineBanner() {
  const { online, lastOkAt } = useConnection();
  if (online) return null;
  return (
    <div role="status" className="border-b border-fall/30 bg-fall-tint">
      <p className="mx-auto max-w-6xl px-4 py-3 text-sm text-fall sm:px-6">
        <span className="font-semibold">Can't reach the data server at {API_BASE_URL}.</span>{' '}
        {lastOkAt ? 'You are seeing the last data received.' : 'Nothing to show yet.'} Retrying every 10 seconds. Make sure the StocXView API is
        running.
      </p>
    </div>
  );
}

export default function NavBar() {
  const { path } = useLocation();
  return (
    <header className="bg-ink text-chalk">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-2 px-4 pt-4 sm:px-6 md:pb-4">
        <Link to="/" className="text-xl font-semibold tracking-tight">
          StocXView
        </Link>
        <div className="md:order-last">
          <ConnectionChip />
        </div>
        <nav aria-label="Main" className="-mx-4 w-full overflow-x-auto px-4 md:mx-0 md:mr-auto md:w-auto md:px-0">
          <ul className="flex gap-1 pb-2 md:pb-0">
            {LINKS.map((link) => {
              const active = isActive(path, link.to);
              return (
                <li key={link.to}>
                  <Link
                    to={link.to}
                    aria-current={active ? 'page' : undefined}
                    className={`block rounded-lg px-3 py-2 text-sm font-medium whitespace-nowrap transition-colors ${
                      active ? 'bg-chalk/12 text-chalk' : 'text-chalk/70 hover:bg-chalk/8 hover:text-chalk'
                    }`}
                  >
                    {link.label}
                    <span aria-hidden="true" className={`mt-1 block h-0.5 rounded-full ${active ? 'bg-saffron' : 'bg-transparent'}`} />
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
