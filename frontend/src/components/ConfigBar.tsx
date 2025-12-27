import { useEffect, useState, useCallback } from "react";
import { fetchJSON } from "./utils.ts";

interface ConfigBarProps {
  apiBase: string;
  setApiBase: (value: string) => void;
}

export const ConfigBar = ({ apiBase, setApiBase }: ConfigBarProps) => {
  const [temp, setTemp] = useState(apiBase);
  const [connecting, setConnecting] = useState(false);
  const [status, setStatus] = useState<{ message: string; tone: "info" | "success" | "error" } | null>(
    null
  );

  useEffect(() => {
    setTemp(apiBase);
  }, [apiBase]);

  const handleConnect = useCallback(async () => {
    const trimmed = temp.trim().replace(/\/$/, "");
    if (!trimmed) {
      setStatus({ message: "Enter a valid API origin", tone: "error" });
      return;
    }

    setConnecting(true);
    setStatus({ message: "Checking backend…", tone: "info" });

    try {
      const endpoint = `${trimmed}/healthz`;
      const response = await fetchJSON(endpoint, {}, 6000);
      if (!response?.ok) {
        throw new Error("Health check returned unexpected payload");
      }
      setApiBase(trimmed);
      setStatus({ message: `Connected to ${trimmed}`, tone: "success" });
      window.dispatchEvent(new CustomEvent("agentic:refresh"));
    } catch (error) {
      console.error("Connection attempt failed", error);
      setStatus({ message: "Unable to reach backend — verify URL", tone: "error" });
    } finally {
      setConnecting(false);
    }
  }, [temp, setApiBase]);

  return (
    <aside className="connection-panel">
      <div className="connection-panel__fields">
        <div className="field-group">
          <span className="field-label">API endpoint</span>
          <input
            value={temp}
            onChange={(e) => setTemp(e.target.value)}
            className="input"
            placeholder="http://localhost:8000"
            aria-label="Backend API origin"
          />
        </div>
        <div className="button-group connection-panel__actions">
          <button className="button" onClick={handleConnect} disabled={connecting}>
            {connecting ? "Connecting…" : "Connect"}
          </button>
        </div>
      </div>
      {status && (
        <div
          className={[
            "message",
            status.tone === "success" ? "message--success" : "",
            status.tone === "error" ? "message--error" : "",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          {status.message}
        </div>
      )}
    </aside>
  );
};
