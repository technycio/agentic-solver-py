import { useState, useEffect, useRef, useCallback } from "react";
import { fetchJSON } from "./utils.ts";

type MessageTone = "info" | "success" | "error";

const SEARCH_DEBOUNCE_MS = 500;
const MESSAGE_DISMISS_MS = 5000;

interface Config {
  system_brief: string;
  search_floor: number;
  search_window: number;
  recent_docs_n: number;
  ollama_model: string;
  num_ctx: number;
  agent_task_timeout: string;
  lab_loop_interval: number;
}

interface SystemControlProps {
  apiBase: string;
}

export const SystemControl = ({ apiBase }: SystemControlProps) => {
  const [config, setConfig] = useState<Config>({
    system_brief: "",
    search_floor: 0.33,
    search_window: 12,
    recent_docs_n: 3,
    ollama_model: "",
    num_ctx: 2000,
    agent_task_timeout: "900",
    lab_loop_interval: 5,
  });

  const [newTaskDescription, setNewTaskDescription] = useState("");
  const [taskPriority, setTaskPriority] = useState(1);
  const [message, setMessage] = useState("");
  const [messageTone, setMessageTone] = useState<MessageTone>("info");
  const [showBriefEditor, setShowBriefEditor] = useState(false);
  const [editedBrief, setEditedBrief] = useState("");
  const [busy, setBusy] = useState({
    brief: false,
    search: false,
    task: false,
    control: false,
    kill: false,
  });
  const [controlAction, setControlAction] = useState<"stop" | "start" | null>(null);

  const searchUpdateTimer = useRef<number | null>(null);
  const pendingSearchParams = useRef<Partial<Config>>({});
  const searchInFlight = useRef(false);
  const messageTimer = useRef<number | null>(null);

  const emitRefresh = useCallback(() => {
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("agentic:refresh"));
    }
  }, []);

  const setMessageWithTone = useCallback((text: string, tone: MessageTone = "info") => {
    setMessage(text);
    setMessageTone(tone);
  }, []);

  useEffect(() => {
    return () => {
      if (searchUpdateTimer.current) {
        clearTimeout(searchUpdateTimer.current);
        searchUpdateTimer.current = null;
      }
      if (messageTimer.current) {
        clearTimeout(messageTimer.current);
        messageTimer.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!message) return;
    if (messageTimer.current) {
      clearTimeout(messageTimer.current);
    }
    messageTimer.current = window.setTimeout(() => {
      setMessage("");
    }, MESSAGE_DISMISS_MS);

    return () => {
      if (messageTimer.current) {
        clearTimeout(messageTimer.current);
        messageTimer.current = null;
      }
    };
  }, [message]);

  useEffect(() => {
    let cancelled = false;

    const loadConfig = async () => {
      try {
        const data = await fetchJSON(`${apiBase}/config`);
        if (!cancelled) {
          setConfig(data);
          setEditedBrief(data.system_brief);
        }
      } catch (error) {
        if (!cancelled) {
          console.error("Failed to load config:", error);
          setMessageWithTone("Failed to load configuration", "error");
        }
      }
    };

    loadConfig();

    return () => {
      cancelled = true;
    };
  }, [apiBase, setMessageWithTone]);



  const flushSearchParams = useCallback(async () => {
    if (searchInFlight.current) return;
    const payload = pendingSearchParams.current;
    if (!Object.keys(payload).length) return;

    pendingSearchParams.current = {};
    searchInFlight.current = true;
    setBusy((prev) => ({ ...prev, search: true }));

    try {
      const response = await fetchJSON(`${apiBase}/config/search_params`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (response.success) {
        const { search_floor, search_window, recent_docs_n } = response;
        setConfig((prev) => ({
          ...prev,
          ...(search_floor !== undefined ? { search_floor } : {}),
          ...(search_window !== undefined ? { search_window } : {}),
          ...(recent_docs_n !== undefined ? { recent_docs_n } : {}),
        }));
        setMessageWithTone("Search parameters updated", "success");
      } else {
        setMessageWithTone(response.error || "Failed to update search parameters", "error");
      }
    } catch {
      setMessageWithTone("Error updating search parameters", "error");
    } finally {
      searchInFlight.current = false;
      setBusy((prev) => ({ ...prev, search: false }));
      if (Object.keys(pendingSearchParams.current).length) {
        if (searchUpdateTimer.current) {
          clearTimeout(searchUpdateTimer.current);
        }
        searchUpdateTimer.current = window.setTimeout(() => {
          flushSearchParams();
        }, SEARCH_DEBOUNCE_MS);
      }
    }
  }, [apiBase, setMessageWithTone]);

  const scheduleSearchParamsUpdate = useCallback(
    (params: Partial<Config>) => {
      setConfig((prev) => ({ ...prev, ...params }));

      pendingSearchParams.current = {
        ...pendingSearchParams.current,
        ...params,
      };

      if (searchUpdateTimer.current) {
        clearTimeout(searchUpdateTimer.current);
      }

      searchUpdateTimer.current = window.setTimeout(() => {
        flushSearchParams();
      }, SEARCH_DEBOUNCE_MS);
    },
    [flushSearchParams]
  );

  const updateSystemBrief = useCallback(async () => {

    const trimmedBrief = editedBrief.trim();
    if (!trimmedBrief) {
      setMessageWithTone("System brief cannot be empty", "error");
      return;
    }

    setBusy((prev) => ({ ...prev, brief: true }));
    setMessage("");

    try {
      const response = await fetchJSON(`${apiBase}/config/system_brief`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ system_brief: trimmedBrief }),
      });

      if (response.success) {
        setConfig((prev) => ({ ...prev, system_brief: trimmedBrief }));
        setEditedBrief(trimmedBrief);
        setMessageWithTone("System brief updated", "success");
        setShowBriefEditor(false);
      } else {
        setMessageWithTone(response.error || "Failed to update system brief", "error");
      }
    } catch {
      setMessageWithTone("Error updating system brief", "error");
    } finally {
      setBusy((prev) => ({ ...prev, brief: false }));
    }
  }, [apiBase, editedBrief, setMessageWithTone]);

  const addTask = useCallback(async () => {

    const description = newTaskDescription.trim();
    if (!description) return;

    setBusy((prev) => ({ ...prev, task: true }));
    setMessage("");

    try {
      const response = await fetchJSON(`${apiBase}/tasks/add`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          description,
          priority: taskPriority,
        }),
      });

      if (response.success) {
        const taskId = response.task?.id;
        setMessageWithTone(
          taskId ? `Task #${taskId} added successfully` : "Task added successfully",
          "success"
        );
        setNewTaskDescription("");
        emitRefresh();
      } else {
        setMessageWithTone(response.error || "Failed to add task", "error");
      }
    } catch {
      setMessageWithTone("Error adding task", "error");
    } finally {
      setBusy((prev) => ({ ...prev, task: false }));
    }
  }, [apiBase, newTaskDescription, taskPriority, emitRefresh, setMessageWithTone]);

  const controlAgent = useCallback(
    async (action: "stop" | "start") => {
      setBusy((prev) => ({ ...prev, control: true }));
      setControlAction(action);
      setMessage("");

      try {
        const response = await fetchJSON(
          `${apiBase}/control/${action}`,
          { method: "POST" },
          15000
        );

        if (response.success) {
          const details: string[] = [];
          if (response.message) details.push(response.message);
          if (typeof response.pending_count === "number") {
            details.push(`Pending: ${response.pending_count}`);
          }
          setMessageWithTone(
            details.join(" • ") || `Agent ${action} request acknowledged`,
            "success"
          );
          emitRefresh();
        } else {
          setMessageWithTone(response.error || `Failed to ${action} agent`, "error");
        }
      } catch {
        setMessageWithTone(`Error ${action}ing agent`, "error");
      } finally {
        setBusy((prev) => ({ ...prev, control: false }));
        setControlAction(null);
      }
    },
    [apiBase, emitRefresh, setMessageWithTone]
  );

  const killAgent = useCallback(async () => {
    const confirmed = window.confirm(
      "Engage the AI kill switch? This brutally terminates all backend processes."
    );
    if (!confirmed) return;

    setBusy((prev) => ({ ...prev, kill: true }));
    setMessageWithTone("Kill switch engaged. Terminating backend…", "info");

    try {
      await fetchJSON(`${apiBase}/control/kill`, { method: "POST" }, 3000);
      setMessageWithTone("Kill switch triggered. Backend shutdown imminent.", "success");
    } catch {
      setMessageWithTone(
        "Kill switch command dispatched. Backend may already be offline.",
        "success"
      );
    } finally {
      setBusy((prev) => ({ ...prev, kill: false }));
      setControlAction(null);
    }
  }, [apiBase, setMessageWithTone]);



  const messageClass = [
    "message",
    messageTone === "error" ? "message--error" : "",
    messageTone === "success" ? "message--success" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section className="section-card control-card">
      <header className="control-card__header">
        <div>
          <h2>System Control</h2>
          <p className="field-help">
            Manage agent loop lifecycle, scheduling cadence, and manual queue entries.
          </p>
        </div>
        <div className="control-card__summary">
          <span className="badge">
            <span>Model:</span>
            <strong>{config.ollama_model || "Not configured"}</strong>
          </span>
          <span className="badge">
            <span>Loop interval:</span>
            <strong>{config.lab_loop_interval}s</strong>
          </span>
        </div>
      </header>

      {message && <div className={messageClass}>{message}</div>}

      <div className="control-stack">
        <div className="config-panel">
          <h3>System Brief</h3>
          <div className="field-group">
            <span className="field-label">Current brief</span>
            <div className="callout">
              <span className="callout-icon">📝</span>
              <span>{config.system_brief || "No system brief set"}</span>
            </div>
          </div>
          {showBriefEditor ? (
            <div className="field-group">
              <textarea
                value={editedBrief}
                onChange={(e) => setEditedBrief(e.target.value)}
                placeholder="Enter system brief..."
              />
              <div className="button-group">
                <button
                  className="button"
                  onClick={updateSystemBrief}
                  disabled={busy.brief}
                >
                  {busy.brief ? "Updating…" : "Save brief"}
                </button>
                <button
                  className="button button--ghost"
                  onClick={() => {
                    setShowBriefEditor(false);
                    setEditedBrief(config.system_brief);
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button className="button button--secondary" onClick={() => setShowBriefEditor(true)}>
              Edit system brief
            </button>
          )}
        </div>

        <div className="config-panel">
          <h3>Search parameters</h3>
          <div className="config-grid config-grid--three">
            <div className="field-group">
              <span className="field-label">Search floor</span>
              <span className="slider-row-value">{config.search_floor.toFixed(2)}</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={config.search_floor}
                onChange={(e) =>
                  scheduleSearchParamsUpdate({ search_floor: parseFloat(e.target.value) })
                }
              />
            </div>
            <div className="field-group">
              <span className="field-label">Search window</span>
              <span className="slider-row-value">{config.search_window}</span>
              <input
                type="range"
                min="5"
                max="50"
                value={config.search_window}
                onChange={(e) =>
                  scheduleSearchParamsUpdate({ search_window: parseInt(e.target.value, 10) })
                }
              />
            </div>
            <div className="field-group">
              <span className="field-label">Recent docs</span>
              <span className="slider-row-value">{config.recent_docs_n}</span>
              <input
                type="range"
                min="1"
                max="20"
                value={config.recent_docs_n}
                onChange={(e) =>
                  scheduleSearchParamsUpdate({ recent_docs_n: parseInt(e.target.value, 10) })
                }
              />
            </div>
          </div>
        </div>

        <div className="config-panel">
          <h3>Manual tasks</h3>
          <div className="field-group">
            <span className="field-label">Task description</span>
            <textarea
              value={newTaskDescription}
              onChange={(e) => setNewTaskDescription(e.target.value)}
              placeholder="Describe the action the agent should perform"
            />
          </div>
          <div className="field-group">
            <span className="field-label">Priority</span>
            <span className="slider-row-value">P{taskPriority}</span>
            <input
              type="range"
              min="1"
              max="5"
              value={taskPriority}
              onChange={(e) => setTaskPriority(parseInt(e.target.value, 10))}
            />
          </div>
          <button
            className="button"
            onClick={addTask}
            disabled={busy.task || !newTaskDescription.trim()}
          >
            {busy.task ? "Adding…" : "Add to queue"}
          </button>
        </div>

        <div className="config-panel">
          <h3>Agent loop</h3>
          <div className="button-group">
            <button
              className="button button--destructive"
              onClick={() => controlAgent("stop")}
              disabled={busy.control}
            >
              {busy.control && controlAction === "stop" ? "Stopping…" : "Stop agent"}
            </button>
            <button
              className="button button--secondary"
              onClick={() => controlAgent("start")}
              disabled={busy.control}
            >
              {busy.control && controlAction === "start" ? "Starting…" : "Start agent"}
            </button>
          </div>
          <button
            className="button button--destructive kill-button"
            onClick={killAgent}
            disabled={busy.kill}
          >
            {busy.kill ? "Engaging kill switch…" : "AI Kill Switch"}
          </button>
          <div className="callout">
            <span className="callout-icon">☠️</span>
            <span>
              Brutally terminates all backend Python processes (per README). Use only when the agent
              is unresponsive—reload mode will not save it.
            </span>
          </div>
          <div className="stat-blocks">
            <div className="stat-block">
              <span className="stat-label">Context window</span>
              <span className="stat-value">{config.num_ctx.toLocaleString()} tokens</span>
            </div>
            <div className="stat-block">
              <span className="stat-label">Task timeout</span>
              <span className="stat-value">{config.agent_task_timeout}s</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
