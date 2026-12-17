"""Persistence for knowledge-graph entities and relationships."""

from __future__ import annotations

import json

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import EntityRow, RelationshipRow
from app.schemas.entity import Entity, Relationship


def _loads(raw: str | None) -> dict[str, object]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


class GraphRepository:
    """CRUD operations for entities and relationships."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------ #
    # Counts + reads
    # ------------------------------------------------------------------ #
    def count_entities(self) -> int:
        return int(self.db.execute(select(func.count(EntityRow.id))).scalar_one())

    def count_relationships(self) -> int:
        return int(self.db.execute(select(func.count(RelationshipRow.id))).scalar_one())

    def existing_entity_ids(self) -> set[str]:
        return set(self.db.execute(select(EntityRow.entity_id)).scalars().all())

    def existing_relationship_ids(self) -> set[str]:
        return set(self.db.execute(select(RelationshipRow.relationship_id)).scalars().all())

    def get_entity_row(self, entity_id: str) -> EntityRow | None:
        stmt = select(EntityRow).where(EntityRow.entity_id == entity_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_entities(self) -> list[EntityRow]:
        stmt = select(EntityRow).order_by(EntityRow.entity_id)
        return list(self.db.execute(stmt).scalars().all())

    def list_relationships(self) -> list[RelationshipRow]:
        return list(self.db.execute(select(RelationshipRow)).scalars().all())

    def search_entities(self, query: str, limit: int = 20) -> list[EntityRow]:
        like = f"%{query.lower()}%"
        stmt = (
            select(EntityRow)
            .where(
                or_(
                    func.lower(EntityRow.entity_id).like(like),
                    func.lower(EntityRow.canonical_name).like(like),
                )
            )
            .order_by(EntityRow.entity_id)
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())

    # ------------------------------------------------------------------ #
    # Writes
    # ------------------------------------------------------------------ #
    def add_entities(self, entities: list[Entity]) -> int:
        """Insert entities that do not already exist (dedupe by entity_id)."""
        existing = self.existing_entity_ids()
        inserted = 0
        for entity in entities:
            if entity.entity_id in existing:
                continue
            self.db.add(
                EntityRow(
                    entity_id=entity.entity_id,
                    entity_type=entity.entity_type,
                    canonical_name=entity.canonical_name,
                    attributes_json=json.dumps(entity.attributes),
                    source_document_id=entity.source_document_id,
                    source_chunk_id=entity.source_chunk_id,
                    source_page=entity.source_page,
                    extraction_method=entity.extraction_method,
                )
            )
            existing.add(entity.entity_id)
            inserted += 1
        self.db.flush()
        return inserted

    def add_relationships(self, relationships: list[Relationship]) -> int:
        """Insert relationships whose endpoints exist and that are not duplicates."""
        entity_ids = self.existing_entity_ids()
        existing_rel = self.existing_relationship_ids()
        inserted = 0
        for rel in relationships:
            if rel.source_entity_id not in entity_ids or rel.target_entity_id not in entity_ids:
                continue
            if rel.relationship_id in existing_rel:
                continue
            self.db.add(
                RelationshipRow(
                    relationship_id=rel.relationship_id,
                    source_entity_id=rel.source_entity_id,
                    relationship_type=rel.relationship_type,
                    target_entity_id=rel.target_entity_id,
                    attributes_json=json.dumps(rel.attributes),
                    source_document_id=rel.source_document_id,
                    source_chunk_id=rel.source_chunk_id,
                    source_page=rel.source_page,
                )
            )
            existing_rel.add(rel.relationship_id)
            inserted += 1
        self.db.flush()
        return inserted

    def delete_for_document(self, document_id: str) -> tuple[int, int]:
        """Delete entities/relationships sourced from a document."""
        entities = self.db.execute(
            select(func.count(EntityRow.id)).where(EntityRow.source_document_id == document_id)
        ).scalar_one()
        relationships = self.db.execute(
            select(func.count(RelationshipRow.id)).where(
                RelationshipRow.source_document_id == document_id
            )
        ).scalar_one()
        self.db.execute(delete(EntityRow).where(EntityRow.source_document_id == document_id))
        self.db.execute(
            delete(RelationshipRow).where(RelationshipRow.source_document_id == document_id)
        )
        self.db.flush()
        return int(entities), int(relationships)

    # ------------------------------------------------------------------ #
    # Serialization
    # ------------------------------------------------------------------ #
    @staticmethod
    def to_entity_model(row: EntityRow) -> Entity:
        return Entity(
            entity_id=row.entity_id,
            entity_type=row.entity_type,  # type: ignore[arg-type]
            canonical_name=row.canonical_name,
            attributes=_loads(row.attributes_json),  # type: ignore[arg-type]
            source_document_id=row.source_document_id,
            source_chunk_id=row.source_chunk_id,
            source_page=row.source_page,
            extraction_method=row.extraction_method,  # type: ignore[arg-type]
        )

    @staticmethod
    def to_relationship_model(row: RelationshipRow) -> Relationship:
        return Relationship(
            relationship_id=row.relationship_id,
            source_entity_id=row.source_entity_id,
            relationship_type=row.relationship_type,  # type: ignore[arg-type]
            target_entity_id=row.target_entity_id,
            attributes=_loads(row.attributes_json),  # type: ignore[arg-type]
            source_document_id=row.source_document_id,
            source_chunk_id=row.source_chunk_id,
            source_page=row.source_page,
        )
