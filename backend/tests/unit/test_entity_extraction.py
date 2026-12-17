"""Unit tests for rule-based entity/relationship extraction."""

from __future__ import annotations

from datetime import UTC, datetime

from app.schemas.document import Chunk, DocumentMetadata
from app.services.entity_extraction import INSURER_ENTITY_ID, extract_from_document


def _meta(
    document_id: str = "DOC-T1",
    doc_type: str = "claim",
    policy_id: str | None = None,
    customer_id: str | None = None,
) -> DocumentMetadata:
    return DocumentMetadata(
        document_id=document_id,
        doc_type=doc_type,
        filename="f.txt",
        source_name="f.txt",
        policy_id=policy_id,
        customer_id=customer_id,
        page_count=1,
        content_hash="x",
        status="ingested",
        ingested_at=datetime.now(UTC),
    )


def _chunk(index: int, text: str, page: int = 1, document_id: str = "DOC-T1") -> Chunk:
    return Chunk(
        chunk_id=f"{document_id}-C{index:04d}",
        document_id=document_id,
        page_number=page,
        chunk_index=index,
        text=text,
        source_name="f.txt",
    )


def test_extracts_claim_relationships() -> None:
    chunks = [
        _chunk(
            0,
            "CLAIM FORM - CLM-2001\nPolicy: POL-1001\nCustomer: CUST-0001\nVehicle: VEH-3001",
        )
    ]
    outcome = extract_from_document(
        _meta(policy_id="POL-1001", customer_id="CUST-0001"), chunks
    )
    entity_ids = {entity.entity_id for entity in outcome.entities}
    assert {"POL-1001", "CUST-0001", "CLM-2001", "VEH-3001"} <= entity_ids

    rel_ids = {rel.relationship_id for rel in outcome.relationships}
    assert "POL-1001|HAS_CLAIM|CLM-2001" in rel_ids
    assert "CLM-2001|BELONGS_TO_POLICY|POL-1001" in rel_ids
    assert "CUST-0001|HAS_POLICY|POL-1001" in rel_ids


def test_extracts_coverage_and_insurer() -> None:
    text = (
        "POLICY WORDING - POL-1001\n"
        "Insurer: Fictitious Mutual (SYNTHETIC)\n"
        "COV-4001 Collision\nCOV-4002 Comprehensive"
    )
    outcome = extract_from_document(
        _meta(doc_type="policy", policy_id="POL-1001"), [_chunk(0, text)]
    )
    rel_ids = {rel.relationship_id for rel in outcome.relationships}
    assert "POL-1001|INCLUDES_COVERAGE|COV-4001" in rel_ids
    assert "POL-1001|INCLUDES_COVERAGE|COV-4002" in rel_ids
    assert f"POL-1001|ISSUED_BY|{INSURER_ENTITY_ID}" in rel_ids
    assert INSURER_ENTITY_ID in {entity.entity_id for entity in outcome.entities}


def test_ownership_and_coverage_patterns() -> None:
    text = (
        "VEHICLE RECORD - VEH-3001\nOwner: CUST-0001 (Ava Thompson)\n"
        "The vehicle is covered by policy POL-1001."
    )
    outcome = extract_from_document(
        _meta(doc_type="vehicle_record", policy_id="POL-1001", customer_id="CUST-0001"),
        [_chunk(0, text)],
    )
    rel_ids = {rel.relationship_id for rel in outcome.relationships}
    assert "CUST-0001|OWNS|VEH-3001" in rel_ids
    assert "POL-1001|COVERS|VEH-3001" in rel_ids


def test_mismatched_vehicle_creates_no_covers_edge() -> None:
    text = (
        "CUSTOMER CORRESPONDENCE - CLM-2007\nPolicy: POL-1004\n"
        "The claim references VEH-3005 which is not listed on POL-1004."
    )
    outcome = extract_from_document(
        _meta(doc_type="correspondence", policy_id="POL-1004", customer_id="CUST-0004"),
        [_chunk(0, text)],
    )
    rel_ids = {rel.relationship_id for rel in outcome.relationships}
    assert "POL-1004|COVERS|VEH-3005" not in rel_ids


def test_no_identifiers_yields_nothing() -> None:
    outcome = extract_from_document(_meta(), [_chunk(0, "plain text with no identifiers")])
    assert outcome.entities == []
    assert outcome.relationships == []
