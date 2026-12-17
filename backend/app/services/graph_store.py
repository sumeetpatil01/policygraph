"""NetworkX-backed knowledge graph behind a small interface.

Graph operations (queries, bounded traversal, export) are isolated here so a
different backend (e.g. Neo4j) could replace NetworkX later. Persistence lives in
SQLite; the in-memory graph is (re)built from persisted records on demand.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import networkx as nx

from app.core.config import get_settings
from app.schemas.entity import Entity, Relationship
from app.schemas.graph import GraphEdge, GraphNode

MAX_RESULT_NODES = 200


@dataclass
class NeighborResult:
    """A subgraph returned by a traversal or domain query."""

    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)


class GraphStore:
    """In-memory directed multigraph of entities and relationships."""

    def __init__(self) -> None:
        self._graph = nx.MultiDiGraph()

    # ------------------------------------------------------------------ #
    # Construction
    # ------------------------------------------------------------------ #
    @classmethod
    def from_models(
        cls, entities: list[Entity], relationships: list[Relationship]
    ) -> GraphStore:
        store = cls()
        store.add_entities(entities)
        store.add_relationships(relationships)
        return store

    def add_entities(self, entities: list[Entity]) -> int:
        added = 0
        for entity in entities:
            if entity.entity_id in self._graph:
                continue
            self._graph.add_node(
                entity.entity_id,
                entity_type=entity.entity_type,
                canonical_name=entity.canonical_name,
                attributes=dict(entity.attributes),
            )
            added += 1
        return added

    def add_relationships(self, relationships: list[Relationship]) -> int:
        added = 0
        for rel in relationships:
            if rel.source_entity_id not in self._graph or rel.target_entity_id not in self._graph:
                continue
            if self._graph.has_edge(rel.source_entity_id, rel.target_entity_id, key=rel.relationship_id):
                continue
            self._graph.add_edge(
                rel.source_entity_id,
                rel.target_entity_id,
                key=rel.relationship_id,
                rel_type=rel.relationship_type,
                relationship_id=rel.relationship_id,
                source_document_id=rel.source_document_id,
                source_chunk_id=rel.source_chunk_id,
                source_page=rel.source_page,
                attributes=dict(rel.attributes),
            )
            added += 1
        return added

    # ------------------------------------------------------------------ #
    # Basic accessors
    # ------------------------------------------------------------------ #
    @property
    def node_count(self) -> int:
        return self._graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        return self._graph.number_of_edges()

    def has_node(self, entity_id: str) -> bool:
        return self._graph.has_node(entity_id)

    def _node(self, entity_id: str) -> GraphNode:
        data = self._graph.nodes[entity_id]
        return GraphNode(
            entity_id=entity_id,
            entity_type=str(data.get("entity_type", "")),
            canonical_name=str(data.get("canonical_name", entity_id)),
            attributes=dict(data.get("attributes", {})),
        )

    @staticmethod
    def _edge(source: str, target: str, data: dict[str, object]) -> GraphEdge:
        return GraphEdge(
            relationship_id=str(data.get("relationship_id", "")),
            source_entity_id=source,
            relationship_type=str(data.get("rel_type", "")),
            target_entity_id=target,
            source_document_id=data.get("source_document_id"),  # type: ignore[arg-type]
            source_chunk_id=data.get("source_chunk_id"),  # type: ignore[arg-type]
            source_page=data.get("source_page"),  # type: ignore[arg-type]
            attributes=dict(data.get("attributes", {})),  # type: ignore[arg-type]
        )

    def get_node(self, entity_id: str) -> GraphNode | None:
        return self._node(entity_id) if self.has_node(entity_id) else None

    def edges_for(self, entity_id: str) -> list[GraphEdge]:
        if not self.has_node(entity_id):
            return []
        edges: list[GraphEdge] = []
        for _, target, data in self._graph.out_edges(entity_id, data=True):
            edges.append(self._edge(entity_id, target, data))
        for source, _, data in self._graph.in_edges(entity_id, data=True):
            edges.append(self._edge(source, entity_id, data))
        return edges

    def search(self, query: str, limit: int = 20) -> list[GraphNode]:
        needle = query.lower()
        matches: list[GraphNode] = []
        for entity_id, data in self._graph.nodes(data=True):
            name = str(data.get("canonical_name", ""))
            if needle in entity_id.lower() or needle in name.lower():
                matches.append(self._node(entity_id))
                if len(matches) >= limit:
                    break
        return matches

    # ------------------------------------------------------------------ #
    # Bounded traversal + domain queries
    # ------------------------------------------------------------------ #
    def neighbors(self, entity_id: str, hops: int | None = None) -> NeighborResult:
        """Return a bounded subgraph around an entity (default max 3 hops)."""
        if not self.has_node(entity_id):
            return NeighborResult()
        settings = get_settings()
        max_hops = settings.max_graph_hops if hops is None else hops
        max_hops = max(0, min(max_hops, settings.max_graph_hops))

        visited: set[str] = {entity_id}
        queue: deque[tuple[str, int]] = deque([(entity_id, 0)])
        edges: list[GraphEdge] = []
        while queue:
            node, depth = queue.popleft()
            if depth >= max_hops:
                continue
            for _, target, data in self._graph.out_edges(node, data=True):
                edges.append(self._edge(node, target, data))
                if target not in visited:
                    visited.add(target)
                    queue.append((target, depth + 1))
            for source, _, data in self._graph.in_edges(node, data=True):
                edges.append(self._edge(source, node, data))
                if source not in visited:
                    visited.add(source)
                    queue.append((source, depth + 1))
            if len(visited) >= MAX_RESULT_NODES:
                break
        return NeighborResult(nodes=[self._node(n) for n in sorted(visited)], edges=_dedupe(edges))

    def _collect(self, node_ids: set[str]) -> NeighborResult:
        nodes = [self._node(n) for n in sorted(node_ids) if self.has_node(n)]
        edges: list[GraphEdge] = []
        for source, target, data in self._graph.edges(data=True):
            if source in node_ids and target in node_ids:
                edges.append(self._edge(source, target, data))
        return NeighborResult(nodes=nodes, edges=_dedupe(edges))

    def claims_for_customer(self, customer_id: str) -> NeighborResult:
        """Customer -> HAS_POLICY -> Policy -> HAS_CLAIM -> Claim."""
        if not self.has_node(customer_id):
            return NeighborResult()
        node_ids = {customer_id}
        for _, policy, data in self._graph.out_edges(customer_id, data=True):
            if data.get("rel_type") == "HAS_POLICY":
                node_ids.add(policy)
                for _, claim, claim_data in self._graph.out_edges(policy, data=True):
                    if claim_data.get("rel_type") == "HAS_CLAIM":
                        node_ids.add(claim)
        return self._collect(node_ids)

    def coverage_for_policy(self, policy_id: str) -> NeighborResult:
        """Policy -> INCLUDES_COVERAGE -> Coverage."""
        if not self.has_node(policy_id):
            return NeighborResult()
        node_ids = {policy_id}
        for _, coverage, data in self._graph.out_edges(policy_id, data=True):
            if data.get("rel_type") == "INCLUDES_COVERAGE":
                node_ids.add(coverage)
        return self._collect(node_ids)

    def policy_for_vehicle(self, vehicle_id: str) -> NeighborResult:
        """Vehicle <- COVERS <- Policy."""
        if not self.has_node(vehicle_id):
            return NeighborResult()
        node_ids = {vehicle_id}
        for policy, _, data in self._graph.in_edges(vehicle_id, data=True):
            if data.get("rel_type") == "COVERS":
                node_ids.add(policy)
        return self._collect(node_ids)

    def export(self) -> NeighborResult:
        """Return the entire graph as nodes + edges for visualization."""
        nodes = [self._node(n) for n in sorted(self._graph.nodes())]
        edges = [
            self._edge(source, target, data)
            for source, target, data in self._graph.edges(data=True)
        ]
        return NeighborResult(nodes=nodes, edges=_dedupe(edges))


def _dedupe(edges: list[GraphEdge]) -> list[GraphEdge]:
    seen: set[str] = set()
    unique: list[GraphEdge] = []
    for edge in edges:
        if edge.relationship_id in seen:
            continue
        seen.add(edge.relationship_id)
        unique.append(edge)
    return unique


def build_graph_from_repository(repository: object) -> GraphStore:
    """Rebuild an in-memory graph from persisted entities/relationships."""
    entities = [
        repository.to_entity_model(row)  # type: ignore[attr-defined]
        for row in repository.list_entities()  # type: ignore[attr-defined]
    ]
    relationships = [
        repository.to_relationship_model(row)  # type: ignore[attr-defined]
        for row in repository.list_relationships()  # type: ignore[attr-defined]
    ]
    return GraphStore.from_models(entities, relationships)
