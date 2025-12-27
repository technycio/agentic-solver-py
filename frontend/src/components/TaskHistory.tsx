import { useState, useEffect, useRef } from "react";
import { fetchJSON } from "./utils.ts";

type Task = {
  id?: number | string;
  description?: string;
  name?: string;
  status?: string;
  completed_at?: string;
  failed_at?: string;
  error?: string;
  priority?: number;
};

const formatTimestamp = (value?: string) => {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
};

export const TaskHistory = ({ apiBase }: { apiBase: string }) => {
  const [history, setHistory] = useState<{ completed: Task[]; failed: Task[] }>({
    completed: [],
    failed: [],
  });
  const [err, setErr] = useState("");
  const [scrollHeight, setScrollHeight] = useState(400);
  const completedListRef = useRef<HTMLDivElement>(null);
  const failedListRef = useRef<HTMLDivElement>(null);
  const taskCardRefs = useRef<(HTMLDivElement | null)[]>([]);

  const fetchHistory = async () => {
    try {
      console.log('TaskHistory: Fetching from', `${apiBase}/tasks_history`);
      const data = await fetchJSON(`${apiBase}/tasks_history`, {}, 15000);
      console.log('TaskHistory: Received data', data);
      
      setHistory({
        completed: Array.isArray(data?.completed) ? data.completed : [],
        failed: Array.isArray(data?.failed) ? data.failed : [],
      });
      setErr("");
      console.log('TaskHistory: State updated with', data?.completed?.length, 'completed tasks');
    } catch (error) {
      console.error('TaskHistory: Fetch error', error);
      setErr(String(error));
    }
  };

  useEffect(() => {
    fetchHistory();
    const interval = setInterval(fetchHistory, 15000);
    return () => clearInterval(interval);
  }, [apiBase]);

  // Auto-scroll to bottom when new tasks are added
  useEffect(() => {
    if (completedListRef.current) {
      completedListRef.current.scrollTop = completedListRef.current.scrollHeight;
    }
    if (failedListRef.current) {
      failedListRef.current.scrollTop = failedListRef.current.scrollHeight;
    }
  }, [history.completed, history.failed]);

  // Calculate scroll height based on last 5 task cards
  useEffect(() => {
    const calculateHeight = () => {
      // Get the last 5 task cards from the completed list
      const lastFiveCompleted = taskCardRefs.current.slice(-5).filter(Boolean);
      
      if (lastFiveCompleted.length > 0) {
        let totalHeight = 0;
        lastFiveCompleted.forEach(card => {
          if (card) {
            totalHeight += card.offsetHeight + 12; // 12px for gap
          }
        });
        setScrollHeight(Math.max(totalHeight, 300));
      }
    };

    // Calculate after a brief delay to ensure DOM is updated
    const timeoutId = setTimeout(calculateHeight, 100);
    return () => clearTimeout(timeoutId);
  }, [history.completed, history.failed]);

  const renderTaskCard = (task: Task, variant: "completed" | "failed", index: number) => {
    const label =
      task.description || task.name || (task.id !== undefined ? `Task ${task.id}` : "Task");
    const timestamp =
      variant === "completed" ? formatTimestamp(task.completed_at) : formatTimestamp(task.failed_at);
    const meta: string[] = [];
    if (task.status) meta.push(task.status);
    if (typeof task.priority === "number") meta.push(`P${task.priority}`);
    if (timestamp) meta.push(timestamp);

    return (
      <div 
        key={`${variant}-${task.id ?? label}`} 
        className="list-item"
        ref={el => {
          taskCardRefs.current[index] = el;
        }}
      >
        <div className="list-item-header">
          <span className="list-item-title">{label}</span>
          <div className="list-item-meta">{meta.join(" • ")}</div>
        </div>
        {variant === "failed" && task.error && (
          <div className="message message--error">{task.error}</div>
        )}
      </div>
    );
  };

  console.log('TaskHistory render:', { completed: history.completed.length, failed: history.failed.length, err });
  
  return (
    <section className="section-card">
      <header className="card-header">
        <h2>Task History</h2>
        <div style={{display: 'flex', gap: '10px', alignItems: 'center'}}>
          <span className="badge">{history.completed.length + history.failed.length} records</span>
          <button className="button button--secondary" onClick={fetchHistory} style={{fontSize: '12px', padding: '4px 8px'}}>
            Refresh
          </button>
        </div>
      </header>
      {err && <div className="message message--error">Failed to fetch history: {err}</div>}
      <div className="collapsible">
        <div>
          <div className="collapsible-header">
            <div className="collapsible-title">✅ Completed</div>
            <div className="collapsible-meta">
              <span className="meta-chip">{history.completed.length}</span>
            </div>
          </div>
          {history.completed.length ? (
            <div ref={completedListRef} className="list" style={{maxHeight: `${scrollHeight}px`, overflowY: 'auto', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-sm)', padding: '8px'}}>
              {history.completed.map((t, index) => renderTaskCard(t, "completed", index))}
            </div>
          ) : (
            <div className="empty-state">No completed tasks yet.</div>
          )}
        </div>
        <div>
          <div className="collapsible-header">
            <div className="collapsible-title">❌ Failed</div>
            <div className="collapsible-meta">
              <span className="meta-chip">{history.failed.length}</span>
            </div>
          </div>
          {history.failed.length ? (
            <div ref={failedListRef} className="list" style={{maxHeight: `${scrollHeight}px`, overflowY: 'auto', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-sm)', padding: '8px'}}>
              {history.failed.map((t, index) => renderTaskCard(t, "failed", index + history.completed.length))}
            </div>
          ) : (
            <div className="empty-state">No failed tasks reported.</div>
          )}
        </div>
      </div>
    </section>
  );
};