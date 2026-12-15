import { useEffect, useSyncExternalStore } from 'react';

const listeners = new Set();

function subscribe(listener) {
  listeners.add(listener);
  window.addEventListener('popstate', listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener('popstate', listener);
  };
}

function currentHref() {
  return window.location.pathname + window.location.search;
}

export function useLocation() {
  const href = useSyncExternalStore(subscribe, currentHref);
  const url = new URL(href, window.location.origin);
  return { path: url.pathname, query: url.searchParams };
}

export function navigate(to, { replace = false } = {}) {
  if (to === currentHref()) return;
  if (replace) {
    window.history.replaceState(null, '', to);
  } else {
    window.history.pushState(null, '', to);
    window.scrollTo(0, 0);
    requestAnimationFrame(() => document.getElementById('main')?.focus({ preventScroll: true }));
  }
  listeners.forEach((listener) => listener());
}

export function companyPath(ticker) {
  return `/companies/${encodeURIComponent(ticker)}`;
}

export function withQuery(path, params) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value) search.set(key, value);
  });
  const text = search.toString();
  return text ? `${path}?${text}` : path;
}

export function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} | StocXView` : 'StocXView: Nifty 20 prices and news mood';
  }, [title]);
}
