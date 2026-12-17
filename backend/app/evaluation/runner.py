"""Golden-set evaluation runner.

Executes the full question-answering pipeline over a labelled dataset and
computes metrics from the ACTUAL outputs. Nothing is hardcoded.
"""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, get_settings
from app.db.graph_repository import GraphRepository
from app.db.repositories import DocumentRepository
from app.evaluation import metrics
from app.schemas.evaluation import (
    EvalCase,
    EvalCaseResult,
    EvalDataset,
    EvalMetrics,
    EvalRunDetail,
)
from app.services.answer_generation import AnswerService
from app.services.embeddings import get_embedding_provider
from app.services.graph_store import build_graph_from_repository
from app.services.llm import get_llm_provider


def _commit_hash() -> str | None:
    """Best-effort short commit hash from CI env or local git."""
    env_sha = os.environ.get("GITHUB_SHA")
    if env_sha:
        return env_sha[:12]
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return result.stdout.strip() or None
    except Exception:  # noqa: BLE001 - never fail a run because of git
        return None


class EvaluationRunner:
    """Run a dataset through the pipeline and compute metrics."""

    def __init__(self, db: Session, dataset: EvalDataset, *, top_k: int | None = None) -> None:
        self.db = db
        self.dataset = dataset
        self.settings = get_settings()
        self.k = top_k or self.settings.default_top_k
        self._llm = get_llm_provider()
        self._embedder = get_embedding_provider()

    def run(self) -> EvalRunDetail:
        graph = build_graph_from_repository(GraphRepository(self.db))
        cases = [self._run_case(case) for case in self.dataset.cases]
        metrics_obj = self._aggregate(cases, graph)

        notes: list[str] = []
        if self._llm.name in {"none", "mock"}:
            notes.append(
                f"LLM provider '{self._llm.name}' is not a real model, so answer and "
                "citation metrics are NOT representative of production quality."
            )
        notes.append("Latency is measured on a single local machine and is not a benchmark.")
        notes.append("All data is synthetic; this is a portfolio prototype.")

        return EvalRunDetail(
            run_id=uuid.uuid4().hex[:12],
            dataset_version=self.dataset.version,
            provider=self._llm.name,
            embedding_provider=self._embedder.name,
            embedding_model=self._embedder.model or "",
            model=self._llm.model or None,
            k=self.k,
            sample_count=len(cases),
            created_at=datetime.now(UTC).isoformat(),
            commit=_commit_hash(),
            metrics=metrics_obj,
            notes=notes,
            cases=cases,
        )

    def _run_case(self, case: EvalCase) -> EvalCaseResult:
        start = time.perf_counter()
        try:
            service = AnswerService(self.db, llm=self._llm)
            response = service.answer(
                request_id=f"eval-{case.case_id}", question=case.question, top_k=self.k
            )
        except Exception as exc:  # noqa: BLE001 - record the failure and continue
            latency = (time.perf_counter() - start) * 1000
            return EvalCaseResult(
                case_id=case.case_id,
                question=case.question,
                tags=case.tags,
                expected_status=case.expected_status,
                predicted_status="error",
                answer="",
                expected_answer_points=case.expected_answer_points,
                abstained=True,
                abstention_correct=metrics.abstention_correct(case.expected_status, "error"),
                latency_ms=round(latency, 2),
                error=f"{type(exc).__name__}: {exc}",
            )

        latency = (time.perf_counter() - start) * 1000
        retrieved_chunks = [item.chunk_id for item in response.evidence]
        retrieved_docs = list(dict.fromkeys(item.document_id for item in response.evidence))

        # Retrieve-level relevance: prefer chunk labels, else document labels.
        if case.relevant_chunk_ids:
            relevant = set(case.relevant_chunk_ids)
            ranked_retrieved = retrieved_chunks
        else:
            relevant = set(case.relevant_document_ids)
            ranked_retrieved = retrieved_docs

        coverage, matched = metrics.answer_point_coverage(
            case.expected_answer_points, response.answer
        )
        citations = [
            {"document_id": c.document_id, "chunk_id": c.chunk_id} for c in response.citations
        ]
        cited_texts = self._cited_texts([c.chunk_id for c in response.citations])

        return EvalCaseResult(
            case_id=case.case_id,
            question=case.question,
            tags=case.tags,
            expected_status=case.expected_status,
            predicted_status=response.status,
            answer=response.answer,
            expected_answer_points=case.expected_answer_points,
            matched_answer_points=matched,
            answer_point_coverage=coverage,
            retrieved_chunk_ids=retrieved_chunks,
            retrieved_document_ids=retrieved_docs,
            retrieval_recall=metrics.retrieval_recall_at_k(relevant, ranked_retrieved, self.k),
            retrieval_precision=metrics.retrieval_precision_at_k(relevant, ranked_retrieved, self.k),
            citation_count=len(citations),
            citation_precision=metrics.citation_precision(citations, relevant),
            citation_coverage=metrics.citation_coverage(
                case.expected_answer_points, cited_texts
            ),
            abstained=response.status != "answered",
            abstention_correct=metrics.abstention_correct(case.expected_status, response.status),
            latency_ms=round(latency, 2),
        )

    def _cited_texts(self, chunk_ids: list[str]) -> list[str]:
        repo = DocumentRepository(self.db)
        texts: list[str] = []
        for chunk_id in chunk_ids:
            row = repo.get_chunk(chunk_id)
            if row is not None:
                texts.append(row.text)
        return texts

    def _aggregate(self, cases: list[EvalCaseResult], graph: object) -> EvalMetrics:
        export = graph.export()  # type: ignore[attr-defined]
        predicted_entities = {node.entity_id for node in export.nodes}
        predicted_relationships = {
            f"{edge.source_entity_id} {edge.relationship_type} {edge.target_entity_id}"
            for edge in export.edges
        }

        expected_entities: set[str] = set()
        expected_relationships: set[str] = set()
        for case in self.dataset.cases:
            expected_entities.update(case.expected_entity_ids)
            for rel in case.expected_relationships:
                if len(rel) == 3:
                    expected_relationships.add(f"{rel[0]} {rel[1]} {rel[2]}")

        entity_p, entity_r, entity_f1 = metrics.set_prf1(expected_entities, predicted_entities)
        rel_p, rel_r, rel_f1 = metrics.set_prf1(expected_relationships, predicted_relationships)

        latencies = [case.latency_ms for case in cases]
        answered_cases = [c for c in cases if c.predicted_status == "answered"]
        abstention_cases = [c for c in cases if c.expected_status != "answered"]
        abstention_hits = sum(1 for c in cases if c.abstention_correct)

        return EvalMetrics(
            case_count=len(cases),
            answered_cases=len(answered_cases),
            abstention_cases=len(abstention_cases),
            answer_point_coverage=metrics.mean(c.answer_point_coverage for c in cases),
            citation_precision=metrics.mean(c.citation_precision for c in cases),
            citation_coverage=metrics.mean(c.citation_coverage for c in cases),
            retrieval_recall_at_k=metrics.mean(c.retrieval_recall for c in cases),
            retrieval_precision_at_k=metrics.mean(c.retrieval_precision for c in cases),
            abstention_accuracy=(abstention_hits / len(cases)) if cases else 0.0,
            entity_precision=entity_p,
            entity_recall=entity_r,
            entity_f1=entity_f1,
            relationship_precision=rel_p,
            relationship_recall=rel_r,
            relationship_f1=rel_f1,
            latency_mean_ms=metrics.mean(latencies),
            latency_p50_ms=metrics.percentile(latencies, 50),
            latency_p95_ms=metrics.percentile(latencies, 95),
            latency_samples=len(latencies),
            k=self.k,
        )
