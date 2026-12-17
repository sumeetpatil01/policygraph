// PolicyGraph application shell with simple tab navigation.
import { useState } from "react";

import { Placeholder } from "./components/Placeholder";
import { SystemStatus } from "./pages/SystemStatus";

type Tab = "ask" | "documents" | "graph" | "evaluation" | "status";

const TABS: { id: Tab; label: string }[] = [
  { id: "ask", label: "Ask" },
  { id: "documents", label: "Documents" },
  { id: "graph", label: "Knowledge Graph" },
  { id: "evaluation", label: "Evaluation" },
  { id: "status", label: "System Status" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("status");

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>PolicyGraph</h1>
          <p className="muted small">
            Insurance document intelligence &amp; knowledge graph — research/portfolio
            prototype.
          </p>
        </div>
      </header>

      <div className="banner">
        All sample insurance data is <strong>fictional / synthetic</strong>. This is a
        research prototype and is <strong>not</strong> for real insurance decisions,
        coverage adjudication, or legal/financial advice.
      </div>

      <nav className="tabs">
        {TABS.map((item) => (
          <button
            key={item.id}
            className={item.id === tab ? "tab active" : "tab"}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <main className="content">
        {tab === "status" && <SystemStatus />}
        {tab === "ask" && (
          <Placeholder
            title="Ask"
            description="Natural-language questions with grounded answers, citations, and graph facts used."
          />
        )}
        {tab === "documents" && (
          <Placeholder
            title="Documents"
            description="Upload synthetic PDF/TXT documents, view ingestion status, warnings, and metadata."
          />
        )}
        {tab === "graph" && (
          <Placeholder
            title="Knowledge Graph"
            description="Search entities, inspect nodes/edges with provenance, and run bounded traversal."
          />
        )}
        {tab === "evaluation" && (
          <Placeholder
            title="Evaluation"
            description="Run the golden-set evaluation and inspect actual metrics and case-level failures."
          />
        )}
      </main>
    </div>
  );
}
