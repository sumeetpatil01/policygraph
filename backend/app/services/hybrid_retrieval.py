"""Hybrid retrieval: semantic vector search + knowledge-graph evidence.

Ranking is a documented, configurable weighted score:
    score = 0.8 * vector_similarity + 0.2 * graph_affinity
where ``graph_affinity`` is the fraction of explicitly mentioned entity IDs
(from the question) that appear in the chunk. This is a simple heuristic, NOT a
learned reranker.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.db.graph_repository import GraphRepository
from app.schemas.query import GraphFact
from app.services.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.graph_store import GraphStore, build_graph_from_repository
from app.services.retrieval import VectorRetriever
from app.services.vector_store import VectorStore, get_vector_store

ID_PATTERNS: dict[str, re.Pattern[str]] = {
    "Customer": re.compile(r"\bCUST-\d{4}\b"),
    "Policy": re.compile(r"\bPOL-\d{4}\b"),
    "Claim": re.compile(r"\bCLM-\d{4}\b"),
    "Vehicle": re.compile(r"\bVEH-\d{4}\b"),
    "Coverage": re.compile(r"\bCOV-\d{4}\b"),
}

VECTOR_WEIGHT = 0.8
GRAPH_WEIGHT = 0.2
MAX_GRAPH_FACTS = 100
GRAPH_FACT_HOPS = 2


@dataclass
class Evidence:
    """A merged evidence chunk with provenance and score."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    doc_type: str | None
    policy_id: str | None
    text: str
    vector_score: float
    score: float
    matched_ids: list[str] = field(default_factory=list)


@dataclass
class HybridResult:
    """Combined evidence and graph facts for one question."""

    evidence: list[Evidence] = field(default_factory=list)
    graph_facts: list[GraphFact] = field(default_factory=list)
    detected_ids: dict[str, list[str]] = field(default_factory=dict)
    vector_candidates: int = 0


def detect_entity_ids(question: str) -> dict[str, list[str]]:
    """Find explicitly mentioned entity IDs in a question."""
    detected: dict[str, list[str]] = {}
    for entity_type, pattern in ID_PATTERNS.items():
        ids = sorted(set(pattern.findall(question)))
        if ids:
            detected[entity_type] = ids
    return detected


class HybridRetriever:
    """Combine vector search and graph facts behind one call."""

    def __init__(
        self,
        db: Session,
        *,
        store: VectorStore | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.db = db
        self.store = store or get_vector_store()
        self.embedder = embedder or get_embedding_provider()

    def retrieve(
        self, question: str, *, top_k: int | None = None, filters: object | None = None
    ) -> HybridResult:
        detected = detect_entity_ids(question)
        graph = build_graph_from_repository(GraphRepository(self.db))
        graph_facts = self._graph_facts(graph, detected)

        retriever = VectorRetriever(store=self.store, embedder=self.embedder)
        chunks = retriever.search(question, top_k=top_k, filters=filters)

        flat_ids = [entity_id for ids in detected.values() for entity_id in ids]
        evidence: list[Evidence] = []
        for chunk in chunks:
            matched = [
                entity_id
                for entity_id in flat_ids
                if entity_id in chunk.text or entity_id == chunk.policy_id
            ]
            affinity = (len(matched) / len(flat_ids)) if flat_ids else 0.0
            score = VECTOR_WEIGHT * chunk.score + GRAPH_WEIGHT * affinity
            evidence.append(
                Evidence(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    filename=chunk.source_name,
                    page_number=chunk.page_number,
                    doc_type=chunk.doc_type,
                    policy_id=chunk.policy_id,
                    text=chunk.text,
                    vector_score=chunk.score,
                    score=round(score, 6),
                    matched_ids=matched,
                )
            )
        evidence.sort(key=lambda item: item.score, reverse=True)

        return HybridResult(
            evidence=evidence,
            graph_facts=graph_facts,
            detected_ids=detected,
            vector_candidates=len(chunks),
        )

    def _graph_facts(
        self, graph: GraphStore, detected: dict[str, list[str]]
    ) -> list[GraphFact]:
        facts: list[GraphFact] = []
        seen: set[str] = set()
        for ids in detected.values():
            for entity_id in ids:
                if not graph.has_node(entity_id):
                    continue
                result = graph.neighbors(entity_id, hops=GRAPH_FACT_HOPS)
                for edge in result.edges:
                    text = (
                        f"{edge.source_entity_id} {edge.relationship_type} "
                        f"{edge.target_entity_id}"
                    )
                    if text in seen:
                        continue
                    seen.add(text)
                    facts.append(
                        GraphFact(
                            fact=text,
                            relationship_type=edge.relationship_type,
                            source_document_id=edge.source_document_id,
                        )
                    )
                    if len(facts) >= MAX_GRAPH_FACTS:
                        return facts
        return facts
