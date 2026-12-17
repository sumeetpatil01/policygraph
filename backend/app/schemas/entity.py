"""Entity and relationship schemas with mandatory provenance.

Every entity and relationship must reference the source document/chunk/page it
was extracted from. Relationship types are constrained to an allow-list.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EntityType = Literal["Customer", "Policy", "Claim", "Vehicle", "Coverage", "Insurer"]

RelationshipType = Literal[
    "OWNS",
    "HAS_POLICY",
    "COVERS",
    "HAS_CLAIM",
    "BELONGS_TO_POLICY",
    "APPLIES_TO_VEHICLE",
    "INCLUDES_COVERAGE",
    "ISSUED_BY",
]

AttributeValue = str | int | float | bool | None


class Entity(BaseModel):
    """A validated graph entity."""

    entity_id: str
    entity_type: EntityType
    canonical_name: str
    attributes: dict[str, AttributeValue] = Field(default_factory=dict)
    source_document_id: str
    source_chunk_id: str | None = None
    source_page: int | None = None
    extraction_method: Literal["rule", "llm", "manual"] = "rule"


class Relationship(BaseModel):
    """A validated directed graph relationship."""

    relationship_id: str
    source_entity_id: str
    relationship_type: RelationshipType
    target_entity_id: str
    attributes: dict[str, AttributeValue] = Field(default_factory=dict)
    source_document_id: str
    source_chunk_id: str | None = None
    source_page: int | None = None
