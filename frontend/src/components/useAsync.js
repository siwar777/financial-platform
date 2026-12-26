import { useCallback, useEffect, useState } from 'react';

/** Loads data, cancels stale requests when `deps` change, and exposes reload(). */
export function useAsync(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: '', loading: true });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setState((s) => ({ ...s, error: '', loading: true }));
    loader(controller.signal)
      .then((data) => active && setState({ data, error: '', loading: false }))
      .catch((e) => active && setState({ data: null, error: e.message, loading: false }));
    return () => { active = false; controller.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { ...state, reload };
}
