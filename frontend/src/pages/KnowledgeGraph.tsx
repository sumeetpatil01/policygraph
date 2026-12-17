// Knowledge graph page: search entities, inspect nodes/edges with provenance,
// and run bounded traversal.
import { useEffect, useState } from "react";

import { ApiError, api } from "../services/api";
import type {
  GraphEdge,
  GraphEntityResponse,
  GraphExportResponse,
  GraphNode,
  GraphNeighborsResponse,
} from "../types/api";

const PRESETS = ["CUST-0001", "POL-1001", "VEH-3001", "CLM-2001"];

export function KnowledgeGraph() {
  const [query, setQuery] = useState("CUST-0001");
  const [results, setResults] = useState<GraphNode[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [entity, setEntity] = useState<GraphEntityResponse | null>(null);
  const [neighbors, setNeighbors] = useState<GraphNeighborsResponse | null>(null);
  const [hops, setHops] = useState(2);
  const [overview, setOverview] = useState<GraphExportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        setOverview(await api.graphExport());
      } catch {
        setOverview(null);
      }
    })();
  }, []);

  async function search(term: string) {
    setError(null);
    try {
      const data = await api.graphSearch(term);
      setResults(data.entities);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Search failed.");
    }
  }

  async function select(entityId: string) {
    setSelected(entityId);
    setError(null);
    try {
      setEntity(await api.graphEntity(entityId));
      setNeighbors(await api.graphNeighbors(entityId, hops));
    } catch (err) {
      setEntity(null);
      setNeighbors(null);
      setError(err instanceof ApiError ? err.message : "Could not load entity.");
    }
  }

  async function reloadNeighbors() {
    if (!selected) return;
    try {
      setNeighbors(await api.graphNeighbors(selected, hops));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Traversal failed.");
    }
  }

  return (
    <div className="stack">
      <div className="card">
        <h3>Search entities</h3>
        <div className="row">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Entity ID or name (e.g. CUST-0001, Ava)"
            onKeyDown={(event) => {
              if (event.key === "Enter") void search(query);
            }}
          />
          <button className="primary" onClick={() => void search(query)}>Search</button>
        </div>
        <div className="examples">
          {PRESETS.map((preset) => (
            <button key={preset} className="chip" onClick={() => void select(preset)}>
              {preset}
            </button>
          ))}
        </div>
        {overview && (
          <p className="muted small">
            Graph contains {overview.node_count} nodes and {overview.edge_count} edges.
          </p>
        )}
        {results.length > 0 && (
          <ul className="entity-list">
            {results.map((node) => (
              <li key={node.entity_id}>
                <button className="link" onClick={() => void select(node.entity_id)}>
                  <span className="mono">{node.entity_id}</span> · {node.entity_type} ·{" "}
                  {node.canonical_name}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {error && <div className="card error">{error}</div>}

      {selected && entity && (
        <div className="card">
          <div className="row space">
            <h3>
              <span className="mono">{entity.entity.entity_id}</span> ({entity.entity.entity_type})
            </h3>
            <span className="badge">{entity.entity.canonical_name}</span>
          </div>

          <div className="row">
            <label>
              Traversal hops
              <input
                type="number"
                min={0}
                max={3}
                value={hops}
                onChange={(event) => setHops(Number(event.target.value))}
              />
            </label>
            <button onClick={() => void reloadNeighbors()}>Re-run traversal</button>
          </div>

          <h4>Edges ({entity.edges.length})</h4>
          <EdgeTable edges={entity.edges} onSelect={(id) => void select(id)} />

          {neighbors && (
            <>
              <h4>
                Traversal ({neighbors.hops} hops) — {neighbors.nodes.length} nodes,{" "}
                {neighbors.edges.length} edges
              </h4>
              <EdgeTable edges={neighbors.edges} onSelect={(id) => void select(id)} />
            </>
          )}
        </div>
      )}
    </div>
  );
}

function EdgeTable({
  edges,
  onSelect,
}: {
  edges: GraphEdge[];
  onSelect: (entityId: string) => void;
}) {
  if (edges.length === 0) {
    return <p className="muted small">No edges.</p>;
  }
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Source</th>
          <th>Relationship</th>
          <th>Target</th>
          <th>Provenance</th>
        </tr>
      </thead>
      <tbody>
        {edges.map((edge) => (
          <tr key={edge.relationship_id}>
            <td>
              <button className="link mono" onClick={() => onSelect(edge.source_entity_id)}>
                {edge.source_entity_id}
              </button>
            </td>
            <td>{edge.relationship_type}</td>
            <td>
              <button className="link mono" onClick={() => onSelect(edge.target_entity_id)}>
                {edge.target_entity_id}
              </button>
            </td>
            <td className="muted small">
              {edge.source_document_id ?? "—"}
              {edge.source_page !== null && ` · p${edge.source_page}`}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

