// Evaluation page: run the golden-set evaluation and inspect actual metrics.
import { useEffect, useState } from "react";

import { ApiError, api } from "../services/api";
import type { EvalCaseResult, EvalRunDetail, EvalRunSummary } from "../types/api";

function pct(value: number | null): string {
  return value === null || value === undefined ? "—" : `${(value * 100).toFixed(1)}%`;
}

function num(value: number | null): string {
  return value === null || value === undefined ? "—" : value.toFixed(3);
}

export function Evaluation() {
  const [runs, setRuns] = useState<EvalRunSummary[]>([]);
  const [detail, setDetail] = useState<EvalRunDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadRuns() {
    try {
      const data = await api.listEvaluationRuns();
      setRuns(data.runs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load runs.");
    }
  }

  useEffect(() => {
    void loadRuns();
  }, []);

  async function runNow() {
    setBusy(true);
    setError(null);
    try {
      const summary = await api.runEvaluation({ top_k: 5 });
      await loadRuns();
      setDetail(await api.getEvaluationRun(summary.run_id));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Evaluation failed. Ingest demo data and configure a provider first.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function openRun(runId: string) {
    try {
      setDetail(await api.getEvaluationRun(runId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load run.");
    }
  }

  return (
    <div className="stack">
      <div className="card">
        <div className="row space">
          <h3>Golden-set evaluation</h3>
          <button className="primary" onClick={() => void runNow()} disabled={busy}>
            {busy ? "Running…" : "Run evaluation (k=5)"}
          </button>
        </div>
        <p className="muted small">
          30 labelled cases over the synthetic dataset. Metrics are computed from actual
          run outputs. Answer quality depends on the configured LLM provider — the report
          states which provider was used.
        </p>
      </div>

      {error && <div className="card error">{error}</div>}

      {runs.length > 0 && (
        <div className="card">
          <h3>Past runs ({runs.length})</h3>
          <ul className="entity-list">
            {runs.map((run) => (
              <li key={run.run_id}>
                <button className="link" onClick={() => void openRun(run.run_id)}>
                  <span className="mono">{run.run_id}</span> · {run.provider} · dataset{" "}
                  {run.dataset_version} · {run.sample_count} cases · {run.created_at}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {detail && <RunView run={detail} />}
    </div>
  );
}

function RunView({ run }: { run: EvalRunDetail }) {
  const m = run.metrics;
  const failures = run.cases.filter(
    (c) => !c.abstention_correct || (c.answer_point_coverage !== null && c.answer_point_coverage < 1) || c.error,
  );
  return (
    <div className="card">
      <div className="row space">
        <h3>
          Run <span className="mono">{run.run_id}</span>
        </h3>
        <span className="badge">{run.provider}</span>
      </div>
      <p className="muted small">
        dataset {run.dataset_version} · embedding {run.embedding_provider} ({run.embedding_model})
        · k={run.k} · samples {run.sample_count} · commit {run.commit ?? "—"}
      </p>

      {run.notes.length > 0 && (
        <ul className="muted small">
          {run.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}

      <table className="table">
        <tbody>
          <tr><td>Answered cases</td><td>{m.answered_cases} / {m.case_count}</td>
              <td>Abstention accuracy</td><td>{pct(m.abstention_accuracy)}</td></tr>
          <tr><td>Retrieval Recall@k</td><td>{num(m.retrieval_recall_at_k)}</td>
              <td>Retrieval Precision@k</td><td>{num(m.retrieval_precision_at_k)}</td></tr>
          <tr><td>Citation precision</td><td>{num(m.citation_precision)}</td>
              <td>Citation coverage</td><td>{num(m.citation_coverage)}</td></tr>
          <tr><td>Answer-point coverage</td><td>{num(m.answer_point_coverage)}</td>
              <td>Entity F1</td><td>{num(m.entity_f1)}</td></tr>
          <tr><td>Relationship F1</td><td>{num(m.relationship_f1)}</td>
              <td>Latency mean / p50 / p95</td>
              <td>
                {m.latency_mean_ms?.toFixed(0) ?? "—"} / {m.latency_p50_ms?.toFixed(0) ?? "—"} /{" "}
                {m.latency_p95_ms?.toFixed(0) ?? "—"} ms
              </td></tr>
        </tbody>
      </table>

      <h4>Failure examples ({failures.length} of {run.cases.length})</h4>
      {failures.length === 0 ? (
        <p className="muted small">No failures recorded (with the current labels/provider).</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Case</th>
              <th>Question</th>
              <th>Expected</th>
              <th>Predicted</th>
              <th>Recall</th>
              <th>Coverage</th>
            </tr>
          </thead>
          <tbody>
            {failures.map((c) => (
              <FailureRow key={c.case_id} c={c} />
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function FailureRow({ c }: { c: EvalCaseResult }) {
  return (
    <tr>
      <td className="mono">{c.case_id}</td>
      <td>{c.question}</td>
      <td>{c.expected_status}</td>
      <td className={c.abstention_correct ? "" : "warn-text"}>{c.predicted_status}</td>
      <td>{num(c.retrieval_recall)}</td>
      <td>{num(c.answer_point_coverage)}</td>
    </tr>
  );
}

