import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { getConnection, subscribeConnection } from './api';

export const FAST = 10_000;
export const SLOW = 60_000;

const cache = new Map();

export function usePoll(key, load, intervalMs = FAST) {
  const [state, setState] = useState(() => ({ key, data: cache.get(key), error: null }));
  const loadRef = useRef(load);

  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    if (key === null) return undefined;
    let cancelled = false;
    let busy = false;
    let failed = false;
    let lastOk = 0;

    async function run() {
      const fresh = !failed && Date.now() - lastOk < intervalMs - 1000;
      if (document.hidden || busy || fresh) return;
      busy = true;
      try {
        const data = await loadRef.current();
        cache.set(key, data);
        failed = false;
        lastOk = Date.now();
        if (!cancelled) setState({ key, data, error: null });
      } catch (error) {
        failed = true;
        if (!cancelled) setState((s) => (s.key === key ? { ...s, error } : { key, data: cache.get(key), error }));
      } finally {
        busy = false;
      }
    }

    function onVisible() {
      if (!document.hidden) run();
    }

    run();
    const timer = setInterval(run, FAST);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      cancelled = true;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [key, intervalMs]);

  const current = state.key === key ? state : { data: cache.get(key), error: null };
  return { data: current.data, error: current.error, loaded: current.data !== undefined };
}

export function useConnection() {
  return useSyncExternalStore(subscribeConnection, getConnection);
}

export function pollMessage({ loaded, error }, what) {
  if (loaded) return null;
  if (error?.status === 404) return `The server has nothing stored here yet.`;
  if (error) return `${what[0].toUpperCase()}${what.slice(1)} couldn't be loaded. Retrying every 10 seconds.`;
  return `Loading ${what}…`;
}
