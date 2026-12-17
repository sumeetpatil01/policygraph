"""Knowledge-graph endpoints: entity lookup, search, bounded traversal, export."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.graph_repository import GraphRepository
from app.db.session import get_db
from app.schemas.graph import (
    GraphEntityResponse,
    GraphExportResponse,
    GraphNeighborsResponse,
    GraphSearchResponse,
)
from app.services.graph_store import build_graph_from_repository

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/entities/{entity_id}", response_model=GraphEntityResponse)
def get_entity(entity_id: str, db: Session = Depends(get_db)) -> GraphEntityResponse:
    """Return an entity and its incident edges (with provenance)."""
    store = build_graph_from_repository(GraphRepository(db))
    node = store.get_node(entity_id)
    if node is None:
        raise NotFoundError(f"Entity '{entity_id}' was not found.")
    return GraphEntityResponse(entity=node, edges=store.edges_for(entity_id))


@router.get("/search", response_model=GraphSearchResponse)
def search_entities(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> GraphSearchResponse:
    """Find entities by ID or canonical name (case-insensitive substring)."""
    store = build_graph_from_repository(GraphRepository(db))
    entities = store.search(q, limit=limit)
    return GraphSearchResponse(query=q, count=len(entities), entities=entities)


@router.get("/neighbors/{entity_id}", response_model=GraphNeighborsResponse)
def get_neighbors(
    entity_id: str,
    hops: int = Query(2, ge=0, le=5),
    db: Session = Depends(get_db),
) -> GraphNeighborsResponse:
    """Return a bounded subgraph around an entity (depth capped by MAX_GRAPH_HOPS)."""
    store = build_graph_from_repository(GraphRepository(db))
    if not store.has_node(entity_id):
        raise NotFoundError(f"Entity '{entity_id}' was not found.")
    effective_hops = min(hops, get_settings().max_graph_hops)
    result = store.neighbors(entity_id, hops=effective_hops)
    return GraphNeighborsResponse(
        entity_id=entity_id, hops=effective_hops, nodes=result.nodes, edges=result.edges
    )


@router.get("/export", response_model=GraphExportResponse)
def export_graph(db: Session = Depends(get_db)) -> GraphExportResponse:
    """Export the full graph (nodes + edges) for visualization."""
    store = build_graph_from_repository(GraphRepository(db))
    result = store.export()
    return GraphExportResponse(
        node_count=len(result.nodes), edge_count=len(result.edges),
        nodes=result.nodes, edges=result.edges,
    )
