"""Unit tests for the NetworkX graph store."""

from __future__ import annotations

from app.schemas.entity import Entity, Relationship
from app.services.graph_store import GraphStore


def _entity(entity_id: str, entity_type: str, name: str | None = None) -> Entity:
    return Entity(
        entity_id=entity_id,
        entity_type=entity_type,  # type: ignore[arg-type]
        canonical_name=name or entity_id,
        source_document_id="DOC-1",
    )


def _rel(source: str, rel_type: str, target: str) -> Relationship:
    return Relationship(
        relationship_id=f"{source}|{rel_type}|{target}",
        source_entity_id=source,
        relationship_type=rel_type,  # type: ignore[arg-type]
        target_entity_id=target,
        source_document_id="DOC-1",
    )


def _build() -> GraphStore:
    entities = [
        _entity("CUST-0001", "Customer", "Ava Thompson"),
        _entity("POL-1001", "Policy"),
        _entity("CLM-2001", "Claim"),
        _entity("VEH-3001", "Vehicle"),
        _entity("COV-4001", "Coverage"),
    ]
    relationships = [
        _rel("CUST-0001", "HAS_POLICY", "POL-1001"),
        _rel("POL-1001", "HAS_CLAIM", "CLM-2001"),
        _rel("POL-1001", "INCLUDES_COVERAGE", "COV-4001"),
        _rel("POL-1001", "COVERS", "VEH-3001"),
    ]
    return GraphStore.from_models(entities, relationships)


def test_counts_and_lookup() -> None:
    store = _build()
    assert store.node_count == 5
    assert store.edge_count == 4
    assert store.get_node("CUST-0001").canonical_name == "Ava Thompson"  # type: ignore[union-attr]


def test_edge_only_when_both_nodes_exist() -> None:
    store = GraphStore.from_models([_entity("A", "Policy")], [_rel("A", "HAS_CLAIM", "MISSING")])
    assert store.edge_count == 0


def test_claims_for_customer() -> None:
    result = _build().claims_for_customer("CUST-0001")
    assert {"CUST-0001", "POL-1001", "CLM-2001"} <= {n.entity_id for n in result.nodes}


def test_coverage_for_policy() -> None:
    result = _build().coverage_for_policy("POL-1001")
    assert "COV-4001" in {n.entity_id for n in result.nodes}


def test_policy_for_vehicle() -> None:
    result = _build().policy_for_vehicle("VEH-3001")
    assert "POL-1001" in {n.entity_id for n in result.nodes}


def test_neighbors_bounded_by_hops() -> None:
    store = _build()
    one_hop = {n.entity_id for n in store.neighbors("CUST-0001", hops=1).nodes}
    assert "POL-1001" in one_hop
    assert "CLM-2001" not in one_hop


def test_neighbors_hops_clamped_to_max() -> None:
    store = _build()
    ids = {n.entity_id for n in store.neighbors("CUST-0001", hops=99).nodes}
    assert "CLM-2001" in ids  # reaches 2 hops within the configured max


def test_missing_node_returns_empty() -> None:
    store = _build()
    assert store.neighbors("NOPE").nodes == []
    assert store.claims_for_customer("NOPE").nodes == []


def test_search_and_export() -> None:
    store = _build()
    assert {n.entity_id for n in store.search("ava")} == {"CUST-0001"}
    export = store.export()
    assert len(export.nodes) == 5
    assert len(export.edges) == 4


def test_edges_carry_provenance() -> None:
    store = _build()
    edges = store.edges_for("POL-1001")
    assert edges
    assert all(edge.source_document_id == "DOC-1" for edge in edges)
