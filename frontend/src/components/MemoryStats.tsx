import { useState, useEffect, useRef, useCallback } from "react";
import { fetchJSON } from "./utils.ts";

export const MemoryStats = ({ apiBase }: { apiBase: string }) => {
  const [metrics, setMetrics] = useState<{ memory_count: number }>({
    memory_count: 0,
  });
  const [err, setErr] = useState("");

  const intervalRef = useRef<number | null>(null);
  const inFlightRef = useRef(false);
  const isMountedRef = useRef(true);

  useEffect(() => {
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const fetchMetrics = useCallback(
    async (force = false) => {
      if (inFlightRef.current) return;
      if (!force && typeof document !== "undefined" && document.visibilityState === "hidden") {
        return;
      }

      inFlightRef.current = true;

      try {
        const data = await fetchJSON(`${apiBase}/memory_metrics`, {}, 12000);
        if (isMountedRef.current) {
          setMetrics(data);
          setErr("");
        }
      } catch (error) {
        if (isMountedRef.current) {
          setErr(String(error));
        }
      } finally {
        inFlightRef.current = false;
      }
    },
    [apiBase]
  );

  useEffect(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }

    const refresh = () => {
      void fetchMetrics();
    };

    refresh();
    intervalRef.current = window.setInterval(refresh, 20000);

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        void fetchMetrics(true);
      }
    };

    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [apiBase, fetchMetrics]);

  useEffect(() => {
    const onRefresh = () => void fetchMetrics(true);
    window.addEventListener("agentic:refresh", onRefresh);
    return () => window.removeEventListener("agentic:refresh", onRefresh);
  }, [fetchMetrics]);

  return (
    <section className="section-card">
      <header className="card-header">
        <h2>Memory Footprint</h2>
        <span className="badge">Vector docs: <strong>{metrics.memory_count}</strong></span>
      </header>
      {err && <div className="message message--error">Failed to fetch memory metrics: {err}</div>}
      <div className="stat-blocks">
        <div className="stat-block">
          <span className="stat-label">Indexed documents</span>
          <span className="stat-value">{metrics.memory_count.toLocaleString()}</span>
        </div>
        <div className="stat-block">
          <span className="stat-label">Storage location</span>
          <span className="stat-value">vector_db.index</span>
        </div>
      </div>
      <p className="field-help">
        Memory operations are persisted across restarts; clearing the queue will not delete embeddings.
      </p>
    </section>
  );
};
