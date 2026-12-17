"""Deterministic (rule-based) entity and relationship extraction.

This extractor recognises the synthetic dataset's known identifier patterns and
a small set of explicit textual cues. It is intentionally conservative: it only
creates an edge when the supporting text is explicit, and it never invents IDs
or dates. Every extracted item carries provenance back to a document + chunk.

An LLM extractor can be added later behind the same ``ExtractionOutcome``
interface; ``extraction_method`` distinguishes the source of each item.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.schemas.document import Chunk, DocumentMetadata
from app.schemas.entity import Entity, Relationship

INSURER_ENTITY_ID = "INS-9001"

ID_PATTERNS: dict[str, re.Pattern[str]] = {
    "Customer": re.compile(r"\bCUST-\d{4}\b"),
    "Policy": re.compile(r"\bPOL-\d{4}\b"),
    "Claim": re.compile(r"\bCLM-\d{4}\b"),
    "Vehicle": re.compile(r"\bVEH-\d{4}\b"),
    "Coverage": re.compile(r"\bCOV-\d{4}\b"),
}

OWNER_RE = re.compile(r"Owner:\s*(CUST-\d{4})")
COVERS_RE = re.compile(r"(?:covered by policy|Listed policy:)\s*(POL-\d{4})", re.IGNORECASE)
INSURER_RE = re.compile(r"Insurer:\s*(.+)")
NAMED_INSURED_RE = re.compile(r"Named insured:\s*([A-Za-z][A-Za-z'’.\- ]+?)\s*\((CUST-\d{4})\)")


@dataclass
class ExtractionOutcome:
    """Entities and relationships extracted from a single document."""

    entities: list[Entity] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)


def _first_occurrence(chunks: list[Chunk], needle: str) -> tuple[str | None, int | None]:
    for chunk in chunks:
        if needle in chunk.text:
            return chunk.chunk_id, chunk.page_number
    if chunks:
        return chunks[0].chunk_id, chunks[0].page_number
    return None, None


def extract_from_document(
    metadata: DocumentMetadata, chunks: list[Chunk]
) -> ExtractionOutcome:
    """Extract validated entities and relationships from one document."""
    document_id = metadata.document_id

    ids_by_type: dict[str, set[str]] = {entity_type: set() for entity_type in ID_PATTERNS}
    for chunk in chunks:
        for entity_type, pattern in ID_PATTERNS.items():
            ids_by_type[entity_type].update(pattern.findall(chunk.text))
    if metadata.policy_id:
        ids_by_type["Policy"].add(metadata.policy_id)
    if metadata.customer_id:
        ids_by_type["Customer"].add(metadata.customer_id)

    customer_names: dict[str, str] = {}
    insurer_name: str | None = None
    for chunk in chunks:
        for match in NAMED_INSURED_RE.finditer(chunk.text):
            customer_names[match.group(2)] = match.group(1).strip()
        if insurer_name is None:
            insurer_match = INSURER_RE.search(chunk.text)
            if insurer_match:
                insurer_name = insurer_match.group(1).strip()

    entities: dict[str, Entity] = {}
    relationships: dict[str, Relationship] = {}

    def add_entity(entity_id: str, entity_type: str, name: str | None = None) -> None:
        if entity_id in entities:
            return
        chunk_id, page = _first_occurrence(chunks, entity_id)
        entities[entity_id] = Entity(
            entity_id=entity_id,
            entity_type=entity_type,  # type: ignore[arg-type]
            canonical_name=name or entity_id,
            attributes={},
            source_document_id=document_id,
            source_chunk_id=chunk_id,
            source_page=page,
            extraction_method="rule",
        )

    for entity_type, ids in ids_by_type.items():
        for entity_id in sorted(ids):
            name = customer_names.get(entity_id) if entity_type == "Customer" else None
            add_entity(entity_id, entity_type, name)

    if insurer_name:
        add_entity(INSURER_ENTITY_ID, "Insurer", insurer_name)

    def add_relationship(source: str, rel_type: str, target: str) -> None:
        if source not in entities or target not in entities:
            return
        rel_id = f"{source}|{rel_type}|{target}"
        if rel_id in relationships:
            return
        chunk_id, page = _first_occurrence(chunks, target)
        relationships[rel_id] = Relationship(
            relationship_id=rel_id,
            source_entity_id=source,
            relationship_type=rel_type,  # type: ignore[arg-type]
            target_entity_id=target,
            source_document_id=document_id,
            source_chunk_id=chunk_id,
            source_page=page,
        )

    policies = ids_by_type["Policy"]
    coverages = ids_by_type["Coverage"]
    vehicles = ids_by_type["Vehicle"]
    claims = ids_by_type["Claim"]

    # Customer -> HAS_POLICY -> Policy (only from explicit document metadata).
    if metadata.policy_id and metadata.customer_id:
        add_relationship(metadata.customer_id, "HAS_POLICY", metadata.policy_id)

    # Policy -> INCLUDES_COVERAGE -> Coverage (single-policy documents only).
    if len(policies) == 1:
        only_policy = next(iter(policies))
        for coverage in sorted(coverages):
            add_relationship(only_policy, "INCLUDES_COVERAGE", coverage)

    # Policy <-> Claim (document-level claim association).
    if metadata.policy_id:
        for claim in sorted(claims):
            add_relationship(metadata.policy_id, "HAS_CLAIM", claim)
            add_relationship(claim, "BELONGS_TO_POLICY", metadata.policy_id)

    # Explicit ownership / coverage statements.
    for chunk in chunks:
        for owner_match in OWNER_RE.finditer(chunk.text):
            owner = owner_match.group(1)
            for vehicle in vehicles:
                if vehicle in chunk.text:
                    add_relationship(owner, "OWNS", vehicle)
        for covers_match in COVERS_RE.finditer(chunk.text):
            policy = covers_match.group(1)
            for vehicle in vehicles:
                if vehicle in chunk.text:
                    add_relationship(policy, "COVERS", vehicle)

    # Policy -> ISSUED_BY -> Insurer.
    if insurer_name and metadata.policy_id:
        add_relationship(metadata.policy_id, "ISSUED_BY", INSURER_ENTITY_ID)

    return ExtractionOutcome(
        entities=list(entities.values()),
        relationships=list(relationships.values()),
    )
