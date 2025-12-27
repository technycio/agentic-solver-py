import { useState, useEffect, useRef, useCallback } from "react";
import { fetchJSON } from "./utils.ts";

type TaskItem = {
  id?: number | string;
  description?: string;
  name?: string;
  status?: string;
  priority?: number;
  owner?: string;
};

type Status = {
  running: boolean;
  last_task: TaskItem | null;
  pending_count?: number;
  pending_preview?: TaskItem[];
  queue_preview?: TaskItem[];
  running_count?: number;
  uptime_seconds?: number;
  loop_state?: string;
  shutdown_requested?: boolean;
};

const formatDuration = (seconds?: number) => {
  if (typeof seconds !== "number" || Number.isNaN(seconds)) return "—";
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  const parts = [] as string[];
  if (hrs) parts.push(`${hrs}h`);
  if (mins) parts.push(`${mins}m`);
  parts.push(`${secs}s`);
  return parts.join(" ");
};

export const StatusCard = ({ apiBase }: { apiBase: string }) => {
  const [status, setStatus] = useState<Status>({
    running: false,
    loop_state: "idle",
    shutdown_requested: false,
    last_task: null,
    pending_count: 0,
    running_count: 0,
    pending_preview: [],
    queue_preview: [],
    uptime_seconds: 0,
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

  const fetchStatus = useCallback(
    async (force = false) => {
      if (inFlightRef.current) return;
      if (!force && typeof document !== "undefined" && document.visibilityState === "hidden") {
        return;
      }

      inFlightRef.current = true;

      try {
        const data = await fetchJSON(`${apiBase}/status`, {}, 12000);
        if (isMountedRef.current) {
          setStatus((prev) => ({
            running: Boolean(data?.running),
            loop_state: typeof data?.loop_state === "string" ? data.loop_state : prev.loop_state,
            shutdown_requested:
              typeof data?.shutdown_requested === "boolean"
                ? data.shutdown_requested
                : prev.shutdown_requested,
            last_task: data?.last_task ?? null,
            pending_count:
              typeof data?.pending_count === "number"
                ? data.pending_count
                : Array.isArray(data?.pending_preview)
                ? data.pending_preview.length
                : prev.pending_count,
            running_count:
              typeof data?.running_count === "number"
                ? data.running_count
                : prev.running_count,
            pending_preview: Array.isArray(data?.pending_preview)
              ? data.pending_preview
              : [],
            queue_preview: Array.isArray(data?.queue_preview)
              ? data.queue_preview
              : prev.queue_preview,
            uptime_seconds:
              typeof data?.uptime_seconds === "number"
                ? data.uptime_seconds
                : prev.uptime_seconds,
          }));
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
      void fetchStatus();
    };

    refresh();
    intervalRef.current = window.setInterval(refresh, 12000);

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        void fetchStatus(true);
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
  }, [apiBase, fetchStatus]);

  useEffect(() => {
    const onRefresh = () => {
      void fetchStatus(true);
    };
    window.addEventListener("agentic:refresh", onRefresh);
    return () => window.removeEventListener("agentic:refresh", onRefresh);
  }, [fetchStatus]);

  const pendingPreview = Array.isArray(status.pending_preview)
    ? status.pending_preview
    : [];
  const queuePreview = Array.isArray(status.queue_preview)
    ? status.queue_preview
    : [];
  const pendingCount =
    typeof status.pending_count === "number" ? status.pending_count : pendingPreview.length;
  const runningCount =
    typeof status.running_count === "number" ? status.running_count : 0;

  const lastTaskLabel = status.last_task
    ? status.last_task.description ||
      status.last_task.name ||
      (status.last_task.id !== undefined ? String(status.last_task.id) : "—")
    : "—";
  const lastTaskStatus = status.last_task?.status;

  const runningBadgeClass = status.running ? "badge badge--success" : "badge badge--danger";

  return (
    <section className="section-card status-card">
      <header className="card-header">
        <h2>Agent Status</h2>
        <div className="status-badges">
          <span className={runningBadgeClass}>{status.running ? "Online" : "Offline"}</span>
          <span className="badge">
            Loop state: <strong>{status.loop_state ?? "unknown"}</strong>
          </span>
        </div>
      </header>

      {err && <div className="message message--error">Failed to sync status: {err}</div>}

      <div className="stat-blocks">
        <div className="stat-block">
          <span className="stat-label">Running tasks</span>
          <span className="stat-value">{runningCount}</span>
        </div>
        <div className="stat-block">
          <span className="stat-label">Pending tasks</span>
          <span className="stat-value">{pendingCount}</span>
        </div>
        <div className="stat-block">
          <span className="stat-label">Shutdown requested</span>
          <span className="stat-value">{status.shutdown_requested ? "Yes" : "No"}</span>
        </div>
        <div className="stat-block">
          <span className="stat-label">Uptime</span>
          <span className="stat-value">{formatDuration(status.uptime_seconds)}</span>
        </div>
      </div>

      <div className="list">
        <div className="list-item">
          <div className="list-item-header">
            <span className="list-item-title">Last task</span>
            {lastTaskStatus && <span className="meta-chip">{lastTaskStatus}</span>}
          </div>
          <div className="list-item-meta">
            <span>{lastTaskLabel}</span>
          </div>
        </div>

        <div className="list-item">
          <div className="list-item-header">
            <span className="list-item-title">Queue preview</span>
            <span className="meta-chip">{queuePreview.length} visible</span>
          </div>
          {queuePreview.length ? (
            <div className="list">
              {queuePreview.slice(0, 5).map((task, idx) => {
                const label =
                  task?.description ||
                  task?.name ||
                  (task?.id !== undefined ? String(task.id) : `task-${idx}`);
                const meta: string[] = [];
                if (task?.status) meta.push(task.status);
                if (typeof task?.priority === "number") meta.push(`P${task.priority}`);
                if (task?.owner) meta.push(`@${task.owner}`);
                return (
                  <div key={`${task?.id ?? task?.description ?? idx}`} className="list-item list-item--nested">
                    <span className="list-item-title">{label}</span>
                    {meta.length > 0 && <div className="list-item-meta">{meta.join(" • ")}</div>}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="empty-state">Queue is currently clear.</div>
          )}
        </div>

        <div className="list-item">
          <div className="list-item-header">
            <span className="list-item-title">Pending snapshot</span>
            <span className="meta-chip">{pendingPreview.length}</span>
          </div>
          {pendingPreview.length ? (
            <div className="list">
              {pendingPreview.slice(0, 5).map((task, idx) => {
                const label =
                  task?.description || task?.name || (task?.id !== undefined ? String(task.id) : `pending-${idx}`);
                const meta: string[] = [];
                if (task?.status) meta.push(task.status);
                if (typeof task?.priority === "number") meta.push(`P${task.priority}`);
                return (
                  <div key={`${task?.id ?? task?.description ?? idx}`} className="list-item list-item--nested">
                    <span className="list-item-title">{label}</span>
                    {meta.length > 0 && <div className="list-item-meta">{meta.join(" • ")}</div>}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="empty-state">Queue is currently clear.</div>
          )}
        </div>
      </div>
    </section>
  );
};
