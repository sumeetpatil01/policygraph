// Documents page: upload, list, inspect, and delete synthetic documents.
import { useEffect, useState, type FormEvent } from "react";

import { ApiError, api } from "../services/api";
import type { Chunk, DocumentDetail, IngestionResult } from "../types/api";

const DOC_TYPES = [
  "policy",
  "claim",
  "endorsement",
  "vehicle_record",
  "coverage_schedule",
  "correspondence",
  "other",
];

export function Documents() {
  const [documents, setDocuments] = useState<DocumentDetail[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [lastResult, setLastResult] = useState<IngestionResult | null>(null);
  const [chunks, setChunks] = useState<Record<string, Chunk[]>>({});

  async function refresh() {
    try {
      const data = await api.listDocuments();
      setDocuments(data.documents);
      setTotal(data.total);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load documents.");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function onUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get("file");
    if (!(file instanceof File) || file.size === 0) {
      setError("Please choose a PDF or TXT file.");
      return;
    }
    setBusy(true);
    setLastResult(null);
    try {
      setLastResult(await api.uploadDocument(form));
      event.currentTarget.reset();
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(documentId: string) {
    if (!window.confirm(`Delete ${documentId}? This removes its chunks, vectors and graph facts.`)) {
      return;
    }
    try {
      await api.deleteDocument(documentId);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed.");
    }
  }

  async function toggleChunks(documentId: string) {
    if (chunks[documentId]) {
      setChunks((prev) => {
        const next = { ...prev };
        delete next[documentId];
        return next;
      });
      return;
    }
    try {
      const data = await api.getChunks(documentId);
      setChunks((prev) => ({ ...prev, [documentId]: data }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load chunks.");
    }
  }

  return (
    <div className="stack">
      <form className="card" onSubmit={(event) => void onUpload(event)}>
        <h3>Upload a synthetic document</h3>
        <p className="muted small">
          PDF or TXT, max 10 MB. Only upload fictional data — this is a prototype.
        </p>
        <div className="grid2">
          <label>
            File
            <input type="file" name="file" accept=".pdf,.txt" required />
          </label>
          <label>
            Document type
            <select name="doc_type" defaultValue="policy">
              {DOC_TYPES.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </label>
          <label>
            Policy ID (optional)
            <input name="policy_id" placeholder="POL-1001" />
          </label>
          <label>
            Customer ID (optional)
            <input name="customer_id" placeholder="CUST-0001" />
          </label>
        </div>
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Uploading…" : "Upload & ingest"}
        </button>
      </form>

      {lastResult && (
        <div className="card">
          <h3>Ingestion result</h3>
          <p>
            <span className="mono">{lastResult.document_id}</span> — {lastResult.status} · pages{" "}
            {lastResult.page_count} · chunks {lastResult.chunk_count} · vectors{" "}
            {lastResult.vector_count} · entities {lastResult.entity_count} · relationships{" "}
            {lastResult.relationship_count}
          </p>
          {lastResult.duplicate_of && (
            <p className="muted small">Duplicate of {lastResult.duplicate_of}</p>
          )}
          {lastResult.warnings.map((warning) => (
            <p key={warning} className="warn-text">⚠ {warning}</p>
          ))}
        </div>
      )}

      {error && <div className="card error">{error}</div>}

      <DocumentList documents={documents} total={total} chunks={chunks} onRefresh={refresh} onToggle={toggleChunks} onDelete={onDelete} />
    </div>
  );
}

function DocumentList({
  documents,
  total,
  chunks,
  onRefresh,
  onToggle,
  onDelete,
}: {
  documents: DocumentDetail[];
  total: number;
  chunks: Record<string, Chunk[]>;
  onRefresh: () => Promise<void>;
  onToggle: (documentId: string) => Promise<void>;
  onDelete: (documentId: string) => Promise<void>;
}) {
  return (
    <div className="card">
      <div className="row space">
        <h3>Documents ({total})</h3>
        <button onClick={() => void onRefresh()}>Refresh</button>
      </div>
      {documents.length === 0 ? (
        <p className="muted small">
          No documents yet. Generate demo data with{" "}
          <span className="mono">python scripts/generate_demo_data.py</span> and{" "}
          <span className="mono">python scripts/ingest_demo_data.py</span>, or upload above.
        </p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Type</th>
              <th>Filename</th>
              <th>Policy</th>
              <th>Pages</th>
              <th>Chunks</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => (
              <DocumentRow
                key={doc.document_id}
                doc={doc}
                chunks={chunks[doc.document_id]}
                onToggle={() => void onToggle(doc.document_id)}
                onDelete={() => void onDelete(doc.document_id)}
              />
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function DocumentRow({
  doc,
  chunks,
  onToggle,
  onDelete,
}: {
  doc: DocumentDetail;
  chunks: Chunk[] | undefined;
  onToggle: () => void;
  onDelete: () => void;
}) {
  return (
    <>
      <tr>
        <td className="mono">{doc.document_id}</td>
        <td>{doc.doc_type}</td>
        <td>{doc.filename}</td>
        <td className="mono">{doc.policy_id ?? "—"}</td>
        <td>{doc.page_count}</td>
        <td>{doc.chunk_count}</td>
        <td>{doc.status}</td>
        <td className="row">
          <button className="small" onClick={onToggle}>
            {chunks ? "Hide chunks" : "Chunks"}
          </button>
          <button className="small danger" onClick={onDelete}>
            Delete
          </button>
        </td>
      </tr>
      {doc.warning && (
        <tr>
          <td colSpan={8} className="warn-text small">
            ⚠ {doc.warning}
          </td>
        </tr>
      )}
      {chunks && (
        <tr>
          <td colSpan={8}>
            <ul className="evidence">
              {chunks.map((chunk) => (
                <li key={chunk.chunk_id}>
                  <span className="mono small">{chunk.chunk_id}</span>
                  <span className="muted small">
                    {" "}· page {chunk.page_number ?? "?"} · {chunk.char_count} chars
                  </span>
                  <div className="muted small">{chunk.text.slice(0, 240)}</div>
                </li>
              ))}
            </ul>
          </td>
        </tr>
      )}
    </>
  );
}

