// System status page: backend health, counts, and configured providers.
// Never displays secret values.
import { useEffect, useState } from "react";

import { ApiError, api } from "../services/api";
import type { StatusResponse } from "../types/api";

type LoadState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; data: StatusResponse };

export function SystemStatus() {
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  async function load() {
    setState({ kind: "loading" });
    try {
      const data = await api.status();
      setState({ kind: "ready", data });
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : "Could not reach the backend. Is it running on port 8000?";
      setState({ kind: "error", message });
    }
  }

  useEffect(() => {
    void load();
  }, []);

  if (state.kind === "loading") {
    return <p className="muted">Loading system status…</p>;
  }

  if (state.kind === "error") {
    return (
      <div className="card error">
        <h3>Backend unavailable</h3>
        <p>{state.message}</p>
        <button onClick={() => void load()}>Retry</button>
      </div>
    );
  }

  const { data } = state;
  const { providers } = data;

  return (
    <div className="stack">
      <div className="card">
        <h3>System status</h3>
        <dl className="kv">
          <dt>API status</dt>
          <dd>{data.status === "ok" ? "OK" : data.status}</dd>
          <dt>Version</dt>
          <dd>{data.version}</dd>
          <dt>Environment</dt>
          <dd>{data.environment}</dd>
          <dt>Synthetic data only</dt>
          <dd>{data.synthetic_data_only ? "Yes" : "No"}</dd>
        </dl>
      </div>

      <div className="card">
        <h3>Index &amp; graph counts</h3>
        <dl className="kv">
          <dt>Documents</dt>
          <dd>{data.document_count}</dd>
          <dt>Chunks</dt>
          <dd>{data.chunk_count}</dd>
          <dt>Vectors</dt>
          <dd>{data.vector_count}</dd>
          <dt>Entities</dt>
          <dd>{data.entity_count}</dd>
          <dt>Relationships</dt>
          <dd>{data.relationship_count}</dd>
        </dl>
      </div>

      <div className="card">
        <h3>Configured providers</h3>
        <dl className="kv">
          <dt>LLM provider</dt>
          <dd>{providers.llm_provider}</dd>
          <dt>LLM configured</dt>
          <dd>{providers.llm_configured ? "Yes" : "No (answers will abstain)"}</dd>
          <dt>LLM model</dt>
          <dd>{providers.llm_model ?? "—"}</dd>
          <dt>Embedding provider</dt>
          <dd>{providers.embedding_provider}</dd>
          <dt>Embedding model</dt>
          <dd>{providers.embedding_model}</dd>
          <dt>Embedding dimension</dt>
          <dd>{providers.embedding_dimension}</dd>
        </dl>
        {!providers.llm_configured && (
          <p className="muted">
            No LLM provider is configured. Ingestion, retrieval, graph exploration
            and evaluation still work; answer generation will return an
            insufficient-evidence response instead of fabricating text.
          </p>
        )}
      </div>

      <p className="muted small">{data.data_notice}</p>
    </div>
  );
}
