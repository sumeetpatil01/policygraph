# Data model

All identifiers are stable and fictional. Formats:

| Entity | Format | Example |
|---|---|---|
| Customer | `CUST-0000` | `CUST-0001` |
| Policy | `POL-1000` | `POL-1001` |
| Claim | `CLM-2000` | `CLM-2001` |
| Vehicle | `VEH-3000` | `VEH-3001` |
| Coverage | `COV-4000` | `COV-4001` |
| Document | `DOC-5000` | `DOC-5001` |

## Entity schema

```python
class Entity(BaseModel):
    entity_id: str
    entity_type: Literal[
        "Customer", "Policy", "Claim", "Vehicle", "Coverage", "Insurer"
    ]
    canonical_name: str
    attributes: dict[str, str | int | float | bool | None]
    source_document_id: str
    source_chunk_id: str | None = None
    source_page: int | None = None
    extraction_method: Literal["rule", "llm", "manual"]
```

## Relationship schema

```python
class Relationship(BaseModel):
    relationship_id: str
    source_entity_id: str
    relationship_type: Literal[
        "OWNS", "HAS_POLICY", "COVERS", "HAS_CLAIM",
        "BELONGS_TO_POLICY", "APPLIES_TO_VEHICLE",
        "INCLUDES_COVERAGE", "ISSUED_BY"
    ]
    target_entity_id: str
    attributes: dict[str, str | int | float | bool | None] = {}
    source_document_id: str
    source_chunk_id: str | None = None
    source_page: int | None = None
```

Every entity and relationship carries **provenance**: the source document,
chunk, and page it was extracted from. A graph edge is only created when both
endpoints exist and a supporting source can be identified.

## Answer schema

```python
class Citation(BaseModel):
    document_id: str
    filename: str
    page_number: int | None
    chunk_id: str
    quoted_support: str | None = None

class AnswerResponse(BaseModel):
    answer: str
    status: Literal["answered", "insufficient_evidence", "needs_clarification"]
    citations: list[Citation]
    graph_facts_used: list[str]
    limitations: list[str]
    request_id: str
```

Every returned citation must correspond to an evidence chunk actually retrieved
for that answer; citations cannot be invented by the model.

## Persistence

- **SQLite** (SQLAlchemy 2.x): documents, chunks, entities, relationships,
  evaluation runs and case results.
- **Chroma**: chunk embeddings + metadata for vector search.
- **NetworkX**: in-memory graph rebuilt from persisted entities/relationships.
