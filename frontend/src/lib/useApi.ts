import { useEffect, useState } from 'react';
import { useOutletContext } from 'react-router-dom';

export interface AppContext {
  refreshKey: number;
}

export function useRefreshKey(): number {
  return useOutletContext<AppContext>().refreshKey;
}

/** Load data from the API, re-running when `deps` change. */
export function useApi<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    loader()
      .then((d) => alive && (setData(d), setError(null)))
      .catch((e) => alive && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error };
}
