// Ask page: grounded question answering with citations and graph facts.
import { useState } from "react";

import { ApiError, api } from "../services/api";
import type { AnswerResponse } from "../types/api";

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "done"; data: AnswerResponse };

const EXAMPLES = [
  "What coverage is listed in policy POL-1001?",
  "Which claims are associated with customer CUST-0001?",
  "Which policy covers vehicle VEH-3001?",
  "What is the phone number of customer CUST-0001?",
];

export function Ask() {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [state, setState] = useState<State>({ kind: "idle" });

  async function submit() {
    if (!question.trim()) return;
    setState({ kind: "loading" });
    try {
      const data = await api.query({ question, top_k: 5 });
      setState({ kind: "done", data });
    } catch (error) {
      setState({
        kind: "error",
        message:
          error instanceof ApiError
            ? error.message
            : "Could not reach the backend. Is it running on port 8000?",
      });
    }
  }

  return (
    <div className="stack">
      <div className="card">
        <h3>Ask a question</h3>
        <textarea
          className="question"
          value={question}
          rows={3}
          onChange={(event) => setQuestion(event.target.value)}
        />
        <div className="row">
          <button className="primary" onClick={() => void submit()} disabled={state.kind === "loading"}>
            {state.kind === "loading" ? "Searching…" : "Ask"}
          </button>
          <span className="muted small">top_k = 5 · hybrid vector + graph retrieval</span>
        </div>
        <div className="examples">
          {EXAMPLES.map((example) => (
            <button key={example} className="chip" onClick={() => setQuestion(example)}>
              {example}
            </button>
          ))}
        </div>
      </div>

      {state.kind === "error" && (
        <div className="card error">
          <h3>Request failed</h3>
          <p>{state.message}</p>
        </div>
      )}

      {state.kind === "done" && <AnswerView data={state.data} />}
    </div>
  );
}

function AnswerView({ data }: { data: AnswerResponse }) {
  const badgeClass =
    data.status === "answered" ? "badge ok" : data.status === "needs_clarification" ? "badge warn" : "badge";
  return (
    <div className="card">
      <div className="row space">
        <h3>Answer</h3>
        <span className={badgeClass}>{data.status.replace(/_/g, " ")}</span>
      </div>

      {!data.provider_configured && (
        <p className="muted small">
          No LLM provider is configured, so no generated answer is shown. Retrieval,
          citations, and graph facts below are real.
        </p>
      )}

      <p className="answer">{data.answer}</p>

      <h4>Citations ({data.citations.length})</h4>
      {data.citations.length === 0 ? (
        <p className="muted small">No verified citations were returned.</p>
      ) : (
        <ul className="citations">
          {data.citations.map((citation) => (
            <li key={citation.chunk_id}>
              <span className="mono">{citation.filename}</span>
              {citation.page_number !== null && <span className="muted"> · page {citation.page_number}</span>}
              <span className="muted small"> · {citation.chunk_id}</span>
              {citation.quoted_support && <div className="quote">“{citation.quoted_support}”</div>}
            </li>
          ))}
        </ul>
      )}

      <h4>Graph facts used ({data.graph_facts_used.length})</h4>
      {data.graph_facts_used.length === 0 ? (
        <p className="muted small">No graph facts were used (no entity IDs detected).</p>
      ) : (
        <ul className="facts">
          {data.graph_facts_used.map((fact) => (
            <li key={fact} className="mono small">{fact}</li>
          ))}
        </ul>
      )}

      {data.limitations.length > 0 && (
        <>
          <h4>Limitations</h4>
          <ul className="muted small">
            {data.limitations.map((limitation) => (
              <li key={limitation}>{limitation}</li>
            ))}
          </ul>
        </>
      )}

      <details>
        <summary className="muted small">Evidence ({data.evidence.length} chunks)</summary>
        <ul className="evidence">
          {data.evidence.map((item) => (
            <li key={item.chunk_id}>
              <span className="mono small">{item.filename}</span>
              <span className="muted small"> · p{item.page_number ?? "?"} · score {item.score.toFixed(3)}</span>
              <div className="muted small">{item.text_preview}</div>
            </li>
          ))}
        </ul>
      </details>
      <p className="muted small">request_id: {data.request_id}</p>
    </div>
  );
}
