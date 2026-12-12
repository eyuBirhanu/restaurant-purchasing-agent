"use client";

import { toast } from "@/components/ui/toast";
import { useCallback, useEffect, useState } from "react";
import { api, ApiRequestError } from "./api";

/** Loads a GET endpoint; reload() refetches. Errors are shown by the caller. */
export const DATA_CHANGED = "rpa:data-changed";

/** Tell every open screen to reload its data. */
export function notifyDataChanged() {
  window.dispatchEvent(new Event(DATA_CHANGED));
}

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiRequestError | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    api<T>(path)
      .then((d) => { if (!cancelled) { setData(d); setError(null); } })
      .catch((e: ApiRequestError) => { if (!cancelled) setError(e); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [path, tick]);

  // Refresh when something changed elsewhere (for example an action confirmed in the chat).
  useEffect(() => {
    const onChange = () => setTick((t) => t + 1);
    window.addEventListener(DATA_CHANGED, onChange);
    return () => window.removeEventListener(DATA_CHANGED, onChange);
  }, []);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading: loading && !data, reload, setData };
}

/** Runs a mutation with a busy flag, a readable error and an optional success message. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(async <T,>(fn: () => Promise<T>, success?: string | ((result: T) => string)): Promise<T | null> => {
    setBusy(true);
    setError(null);
    try {
      const result = await fn();
      if (success) toast(typeof success === "string" ? success : success(result));
      return result;
    } catch (e) {
      setError(e instanceof ApiRequestError ? e.message : "Something went wrong.");
      return null;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run, setError };
}
