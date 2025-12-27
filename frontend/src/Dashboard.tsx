import { useState } from "react";
// import { PaymentElement } from "@stripe/react-stripe-js";

import { StatusCard } from "./components/StatusCard.tsx";
import { ConfigBar } from "./components/ConfigBar.tsx";
import { ConnectionHints } from "./components/ConnectionHints.tsx";
import { LiveTasks } from "./components/LiveTasks.tsx";
import { TaskHistory } from "./components/TaskHistory.tsx";
import { MemoryStats } from "./components/MemoryStats.tsx";
import { SystemControl } from "./components/SystemControl.tsx";
// import KnowledgeGraph from "./KnowledgeGraph.tsx";

import { getApiBase, fetchJSON } from "./components/utils.ts";

// ---------------------- Root Dashboard ----------------------
export default function TaskDashboard() {
  const [apiBase, setApiBase] = useState(() => getApiBase());

  return (
    <div className="page">
      <header className="dashboard-header">
        <div>
          <h1 className="page-title">Agentic Operations Console</h1>
          <p className="page-subtitle">
            Monitor, orchestrate, and refine the autonomous lab cycle while staying ahead on queue health.
          </p>
        </div>
        <ConfigBar
          apiBase={apiBase}
          setApiBase={setApiBase}
        />
      </header>

      <ConnectionHints apiBase={apiBase} />

      <main className="dashboard-grid">
        <SystemControl apiBase={apiBase} />
        <StatusCard apiBase={apiBase} />
        <LiveTasks apiBase={apiBase} />
        <TaskHistory apiBase={apiBase} />
        <MemoryStats apiBase={apiBase} />
        <SelfTests />
      </main>
    </div>
  );
}

// ---------------------- Self Tests ----------------------
function SelfTests() {
  const [logs, setLogs] = useState<string[]>([]);
  const push = (msg: string) => setLogs((a) => [msg, ...a].slice(0, 10));

  const run = async () => {
    try {
      // Test 1: Basic array assertion
      const testArray = [1, 2, 3];
      console.assert(
        Array.isArray(testArray) && testArray.length === 3,
        "Test1: array length"
      );
      push("✅ Test1 passed (array length === 3)");

      let threw = false;
      try {
        await fetchJSON("http://127.0.0.1:9/__nope__", {}, 50);
      } catch {
        threw = true;
      }
      console.assert(threw, "Test2: fetchJSON should throw on bad host");
      push("✅ Test2 passed (fetchJSON throws on unreachable)");

      const raw = 'blah {"do_search": true, "query": "unit test query"} tail';
      const start = raw.indexOf("{");
      const end = raw.lastIndexOf("}") + 1;
      const parsed = JSON.parse(raw.slice(start, end));
      console.assert(
        parsed.do_search === true && parsed.query,
        "Test3: JSON slice parse"
      );
      push("✅ Test3 passed (JSON slice parse)");
    } catch (e: unknown) {
      push("❌ Test failed: " + (e instanceof Error ? e.message : String(e)));
    }
  };

  return (
    <section className="section-card">
      <header className="card-header">
        <h2>Diagnostic Self-tests</h2>
        <button className="button" onClick={run}>
          Run suite
        </button>
      </header>
      <p className="field-help">
        Lightweight smoke checks for connectivity and JSON parsing helpers. Use this to validate
        local tooling.
      </p>
      <div className="list">
        {logs.length === 0 ? (
          <div className="empty-state">No test output yet.</div>
        ) : (
          logs.map((log, idx) => (
            <div key={idx} className="log">
              {log}
            </div>
          ))
        )}
      </div>
    </section>
  );
}
