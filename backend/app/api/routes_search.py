"""Vector search diagnostics endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.query import SearchHit, SearchRequest, SearchResponse
from app.services.retrieval import VectorRetriever

router = APIRouter(tags=["search"])


def _preview(text: str, limit: int = 240) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[:limit] + "…"


@router.post("/search", response_model=SearchResponse, summary="Vector search (diagnostics)")
def search(request: SearchRequest) -> SearchResponse:
    """Return the top-k most similar chunks with document/page/chunk provenance."""
    retriever = VectorRetriever()
    chunks = retriever.search(request.query, top_k=request.top_k, filters=request.filters)
    hits = [
        SearchHit(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            page_number=chunk.page_number,
            chunk_index=chunk.chunk_index,
            source_name=chunk.source_name,
            doc_type=chunk.doc_type,
            policy_id=chunk.policy_id,
            score=chunk.score,
            text_preview=_preview(chunk.text),
        )
        for chunk in chunks
    ]
    return SearchResponse(
        query=request.query,
        top_k=request.top_k,
        count=len(hits),
        hits=hits,
        embedding_provider=retriever.embedder.name,
        embedding_dimension=retriever.embedder.dimension,
    )
