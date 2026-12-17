"""Knowledge-graph API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    """A node to display in the UI."""

    entity_id: str
    entity_type: str
    canonical_name: str
    attributes: dict[str, object] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """An edge with provenance for display/audit."""

    relationship_id: str
    source_entity_id: str
    relationship_type: str
    target_entity_id: str
    source_document_id: str | None = None
    source_chunk_id: str | None = None
    source_page: int | None = None
    attributes: dict[str, object] = Field(default_factory=dict)


class GraphEntityResponse(BaseModel):
    """An entity plus its immediate edges."""

    entity: GraphNode
    edges: list[GraphEdge]


class GraphSearchResponse(BaseModel):
    """Entity search results."""

    query: str
    count: int
    entities: list[GraphNode]


class GraphNeighborsResponse(BaseModel):
    """Bounded traversal result."""

    entity_id: str
    hops: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class GraphExportResponse(BaseModel):
    """Full graph export for visualization."""

    node_count: int
    edge_count: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]
