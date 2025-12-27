import { useTransition, animated } from "@react-spring/web";
import { useEffect, useState, useRef, useCallback } from "react";

import { fetchJSON } from "./utils.ts";

const MAX_VISIBLE_TASKS = 6;
const SCROLL_SPEED = 50;

interface LiveTasksProps {
  apiBase: string;
}

type Task = {
  id?: string | number;
  description?: string;
  name?: string;
  status?: string;
  priority?: number;
  owner?: string;
};

type PollRef =
  | { type: "mock"; id: ReturnType<typeof setInterval> }
  | { type: "poll"; id: ReturnType<typeof setInterval> }
  | { type: "sse"; evt: EventSource }
  | null;

const toTaskList = (items: unknown[]): Task[] => {
  if (!Array.isArray(items)) return [];
  return items.map((item, idx) => {
    const obj = item as Record<string, unknown>;
    const candidateId = obj?.id ?? obj?.task_id ?? `pending-${idx}`;
    const descriptionCandidate =
      typeof obj?.description === "string" && obj.description.trim()
        ? obj.description
        : typeof obj?.name === "string" && obj.name.trim()
        ? obj.name
        : `Task ${candidateId}`;

    return {
      id: String(candidateId),
      description: descriptionCandidate,
      status: typeof obj?.status === "string" ? obj.status : "pending",
      priority: typeof obj?.priority === "number" ? obj.priority : undefined,
      owner: typeof obj?.owner === "string" ? obj.owner : undefined,
    };
  });
};

export const LiveTasks = ({ apiBase }: LiveTasksProps) => {

  const [tasks, setTasks] = useState<Task[]>([]);
  const [mode, setMode] = useState("idle");
  const pollRef = useRef<PollRef>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const autoScrollRef = useRef<number | null>(null);

  const refreshSnapshot = useCallback(async () => {
    try {
      const status = await fetchJSON(`${apiBase}/status`, {}, 12000).catch(() => null);
      const queue = Array.isArray(status?.queue_preview) ? status.queue_preview : [];
      const pending = Array.isArray(status?.pending_preview) ? status.pending_preview : [];
      const last = status?.last_task ? [status.last_task] : [];
      const fallback = queue.length ? queue : pending;
      const nextTasks = fallback.length ? fallback : last;
      setTasks(toTaskList(nextTasks));
    } catch (error) {
      console.warn("LiveTasks refresh failed", error);
    }
  }, [apiBase]);

  useEffect(() => {
    cleanup();

    try {
      const url = `${apiBase}/tasks_stream`;
      const evt = new EventSource(url);
      setMode("sse");
      evt.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data || "[]");
          setTasks(toTaskList(data));
        } catch (err) {
          console.error("SSE parse error:", err);
        }
      };
      evt.onerror = () => {
        evt.close();
        startPolling();
      };
      pollRef.current = { type: "sse", evt };
    } catch {
      startPolling();
    }

    return cleanup;

    function startPolling() {
      setMode("polling");
      let errorCount = 0;
      const maxErrors = 5;

      const id = setInterval(async () => {
        if (typeof document !== "undefined" && document.visibilityState === "hidden") {
          return;
        }

        try {
          await refreshSnapshot();
          errorCount = 0;
          setMode("polling");
        } catch (e) {
          console.warn("Polling error:", e);
          errorCount++;

          if (errorCount >= maxErrors) {
            console.error(`Stopping polling after ${maxErrors} consecutive failures`);
            setMode("error");
            clearInterval(id);
            pollRef.current = null;
            return;
          }

          setMode("error");
        }
      }, 12000);

      pollRef.current = { type: "poll", id };
    }

    function cleanup() {
      const ref = pollRef.current;
      if (!ref) return;
      if (ref.type === "poll" || ref.type === "mock") clearInterval(ref.id);
      if (ref.type === "sse") ref.evt.close();
      pollRef.current = null;
    }
  }, [apiBase, refreshSnapshot]);

  useEffect(() => {
    const onRefresh = () => {
      void refreshSnapshot();
    };
    window.addEventListener("agentic:refresh", onRefresh);
    return () => window.removeEventListener("agentic:refresh", onRefresh);
  }, [refreshSnapshot]);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container || tasks.length <= MAX_VISIBLE_TASKS) {
      if (autoScrollRef.current) {
        cancelAnimationFrame(autoScrollRef.current);
        autoScrollRef.current = null;
      }
      return;
    }

    let lastTime = 0;
    const scroll = (timestamp: number) => {
      if (!lastTime) lastTime = timestamp;
      const deltaTime = timestamp - lastTime;

      const scrollAmount = (SCROLL_SPEED * deltaTime) / 1000;
      container.scrollTop += scrollAmount;

      if (container.scrollTop >= container.scrollHeight - container.clientHeight) {
        container.scrollTop = 0;
      }

      lastTime = timestamp;
      autoScrollRef.current = requestAnimationFrame(scroll);
    };

    autoScrollRef.current = requestAnimationFrame(scroll);

    return () => {
      if (autoScrollRef.current) {
        cancelAnimationFrame(autoScrollRef.current);
        autoScrollRef.current = null;
      }
    };
  }, [tasks.length]);

  const getStatusStyle = (status: string) => {
    switch (status?.toLowerCase()) {
      case "running":
        return { color: "#10b981", icon: "🟢" };
      case "queued":
      case "pending":
        return { color: "#f59e0b", icon: "🟡" };
      case "completed":
        return { color: "#6366f1", icon: "🔵" };
      case "failed":
      case "error":
        return { color: "#ef4444", icon: "🔴" };
      default:
        return { color: "#6b7280", icon: "⚪" };
    }
  };

  const trans = useTransition(tasks, {
    from: { opacity: 0, y: -16 },
    enter: { opacity: 1, y: 0 },
    leave: { opacity: 0, y: -16 },
    keys: (t) => t?.id || t?.name || Math.random(),
  });

  return (
    <section className="section-card">
      <header className="card-header">
        <h2>Live Queue</h2>
        <span className="badge">Mode: <strong>{mode}</strong></span>
      </header>
      <div
        ref={scrollContainerRef}
        className="task-stream-list"
        onMouseEnter={() => {
          if (autoScrollRef.current) {
            cancelAnimationFrame(autoScrollRef.current);
            autoScrollRef.current = null;
          }
        }}
        onMouseLeave={() => {
          if (tasks.length > MAX_VISIBLE_TASKS) {
            let lastTime = 0;
            const scroll = (timestamp: number) => {
              if (!lastTime) lastTime = timestamp;
              const deltaTime = timestamp - lastTime;

              const container = scrollContainerRef.current;
              if (!container) return;

              const scrollAmount = (SCROLL_SPEED * deltaTime) / 1000;
              container.scrollTop += scrollAmount;

              if (container.scrollTop >= container.scrollHeight - container.clientHeight) {
                container.scrollTop = 0;
              }

              lastTime = timestamp;
              autoScrollRef.current = requestAnimationFrame(scroll);
            };
            autoScrollRef.current = requestAnimationFrame(scroll);
          }
        }}
      >
        {trans((spr, task) => {
          const statusStyle = getStatusStyle(task?.status ?? "");
          const label =
            (typeof task?.description === "string" && task.description) ||
            (typeof task?.name === "string" && task.name) ||
            (task?.id !== undefined ? String(task.id) : "—");
          const details: string[] = [];
          if (task?.status) details.push(task.status);
          if (typeof task?.priority === "number") details.push(`P${task.priority}`);
          if (task?.owner) details.push(`@${task.owner}`);

          return (
            <animated.div
              className="task-stream-item"
              style={{
                opacity: spr.opacity,
                transform: spr.y.to((v) => `translate3d(0, ${v}px, 0)`),
              }}
            >
              <div className="task-stream-status" style={{ color: statusStyle.color }}>
                {statusStyle.icon}
              </div>
              <div className="task-stream-body">
                <div className="task-stream-title">{label}</div>
                <div className="task-stream-meta" style={{ color: statusStyle.color }}>
                  {details.length ? details.join(" • ") : "unknown"}
                </div>
              </div>
            </animated.div>
          );
        })}
        {tasks.length === 0 && <div className="empty-state">No live tasks</div>}
      </div>
    </section>
  );
};
