"""Grounded answer generation with citation verification and safe abstention.

Pipeline: hybrid retrieval -> evidence-only prompt -> LLM -> JSON schema
validation -> citation verification against retrieved evidence. Any citation
that does not correspond to a retrieved chunk is dropped, and an "answered"
status without a verified citation is downgraded to ``insufficient_evidence``.
"""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ProviderError
from app.core.logging import get_logger
from app.schemas.query import (
    AnswerResponse,
    Citation,
    EvidenceItem,
    RetrievalDiagnostics,
)
from app.services.hybrid_retrieval import (
    GRAPH_WEIGHT,
    VECTOR_WEIGHT,
    HybridResult,
    HybridRetriever,
)
from app.services.llm import LLMProvider, get_llm_provider
from app.services.prompts import SYSTEM_PROMPT, build_user_prompt

logger = get_logger(__name__)

MAX_EVIDENCE_FOR_PROMPT = 8


def _preview(text: str, limit: int = 280) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[:limit] + "…"


def _parse_model_json(raw: str) -> tuple[dict | None, str | None]:
    """Extract a JSON object from a model response (tolerating code fences)."""
    if not raw or not raw.strip():
        return None, "The model returned an empty response."
    text = raw.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None, "The model response contained no JSON object."
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None, "The model response was not valid JSON."
    if not isinstance(parsed, dict):
        return None, "The model response JSON was not an object."
    return parsed, None


class AnswerService:
    """Produce a grounded answer (or an honest abstention) for a question."""

    def __init__(
        self,
        db: Session,
        *,
        llm: LLMProvider | None = None,
        retriever: HybridRetriever | None = None,
    ) -> None:
        self.db = db
        self.settings = get_settings()
        self.llm = llm or get_llm_provider()
        self._retriever = retriever

    @property
    def retriever(self) -> HybridRetriever:
        if self._retriever is None:
            self._retriever = HybridRetriever(self.db)
        return self._retriever

    def answer(
        self,
        *,
        request_id: str,
        question: str,
        top_k: int | None = None,
        filters: object | None = None,
    ) -> AnswerResponse:
        hybrid = self.retriever.retrieve(question, top_k=top_k, filters=filters)
        base = self._base_response(request_id, hybrid)

        threshold = self.settings.min_evidence_score
        top_score = hybrid.evidence[0].score if hybrid.evidence else 0.0
        if (not hybrid.evidence or top_score < threshold) and not hybrid.graph_facts:
            return AnswerResponse(
                answer=(
                    "Insufficient evidence: no sufficiently relevant documents or graph "
                    "facts were found for this question."
                ),
                status="insufficient_evidence",
                citations=[],
                limitations=[
                    f"No retrieved evidence met the minimum relevance threshold ({threshold})."
                ],
                **base,
            )

        if not self.llm.configured:
            return AnswerResponse(
                answer=(
                    "No language-model provider is configured, so a grounded answer "
                    "cannot be generated. Relevant evidence was retrieved and is shown "
                    "for reference."
                ),
                status="insufficient_evidence",
                citations=[],
                limitations=["LLM provider not configured (set LLM_PROVIDER and LLM_API_KEY)."],
                **base,
            )

        prompt = build_user_prompt(
            question,
            [
                {
                    "chunk_id": item.chunk_id,
                    "document_id": item.document_id,
                    "page_number": item.page_number,
                    "doc_type": item.doc_type,
                    "text": item.text,
                }
                for item in hybrid.evidence[:MAX_EVIDENCE_FOR_PROMPT]
            ],
            [fact.fact for fact in hybrid.graph_facts],
        )

        try:
            raw = self.llm.generate(
                system=SYSTEM_PROMPT,
                user=prompt,
                max_output_tokens=self.settings.llm_max_output_tokens,
            )
        except Exception as exc:  # noqa: BLE001 - surface a clean service error
            logger.warning("LLM call failed: %s", type(exc).__name__)
            raise ProviderError(
                "The language-model provider failed or timed out. No answer was generated."
            ) from exc

        parsed, error = _parse_model_json(raw)
        if parsed is None:
            return AnswerResponse(
                answer=(
                    "The model did not return a valid structured response, so no "
                    "ungrounded text is shown."
                ),
                status="insufficient_evidence",
                citations=[],
                limitations=[error or "Unparseable model response."],
                **base,
            )

        return self._finalize(parsed, hybrid, base)

    def _base_response(self, request_id: str, hybrid: HybridResult) -> dict[str, object]:
        diagnostics = RetrievalDiagnostics(
            vector_candidates=hybrid.vector_candidates,
            graph_facts=len(hybrid.graph_facts),
            detected_entity_ids=hybrid.detected_ids,
            used_weights={"vector": VECTOR_WEIGHT, "graph": GRAPH_WEIGHT},
        )
        evidence_items = [
            EvidenceItem(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                filename=item.filename,
                page_number=item.page_number,
                doc_type=item.doc_type,
                policy_id=item.policy_id,
                score=item.score,
                origin="vector",
                text_preview=_preview(item.text),
            )
            for item in hybrid.evidence
        ]
        return {
            "request_id": request_id,
            "evidence": evidence_items,
            "graph_fact_details": hybrid.graph_facts,
            "graph_facts_used": [fact.fact for fact in hybrid.graph_facts],
            "retrieval": diagnostics,
            "provider_configured": self.llm.configured,
        }

    def _finalize(
        self, parsed: dict, hybrid: HybridResult, base: dict[str, object]
    ) -> AnswerResponse:
        evidence_by_chunk = {item.chunk_id: item for item in hybrid.evidence}

        status = str(parsed.get("status", "answered")).lower()
        if status not in {"answered", "insufficient_evidence", "needs_clarification"}:
            status = "answered"

        answer_text = str(parsed.get("answer", "")).strip()
        limitations = [str(item) for item in parsed.get("limitations", []) if item]

        citations: list[Citation] = []
        raw_citations = parsed.get("citations") or []
        if isinstance(raw_citations, list):
            for candidate in raw_citations:
                if not isinstance(candidate, dict):
                    continue
                chunk_id = str(candidate.get("chunk_id", ""))
                evidence = evidence_by_chunk.get(chunk_id)
                if evidence is None:
                    limitations.append(
                        f"Dropped a citation to unknown evidence id '{chunk_id}'."
                    )
                    continue
                quoted = candidate.get("quoted_support")
                citations.append(
                    Citation(
                        document_id=evidence.document_id,
                        filename=evidence.filename,
                        page_number=evidence.page_number,
                        chunk_id=chunk_id,
                        quoted_support=str(quoted) if quoted else None,
                    )
                )

        if status == "answered" and not citations:
            status = "insufficient_evidence"
            limitations.append(
                "Downgraded to insufficient_evidence: no verified citations supported the answer."
            )
            answer_text = answer_text or "No evidence-backed answer could be produced."

        if status == "answered" and not hybrid.evidence:
            status = "insufficient_evidence"
            answer_text = answer_text or "No evidence was retrieved."

        if not answer_text:
            answer_text = "No answer could be produced from the available evidence."

        return AnswerResponse(
            answer=answer_text,
            status=status,  # type: ignore[arg-type]
            citations=citations,
            limitations=limitations,
            **base,
        )
