import { useCallback, useEffect, useState } from "react";

export function useApi(loader, deps = []) {
  const [state, setState] = useState({ loading: true, error: "", data: null });

  const reload = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: "" }));
    try {
      const data = await loader();
      setState({ loading: false, error: "", data });
    } catch (error) {
      setState({ loading: false, error: error.message || "The request failed.", data: null });
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    reload();
  }, [reload]);

  return { ...state, reload };
}
