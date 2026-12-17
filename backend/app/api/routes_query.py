"""Grounded question-answering endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.logging import request_id_var
from app.db.session import get_db
from app.schemas.query import AnswerResponse, QueryRequest
from app.services.answer_generation import AnswerService

router = APIRouter(tags=["query"])


@router.post("/query", response_model=AnswerResponse, summary="Ask a grounded question")
def query(request: QueryRequest, db: Session = Depends(get_db)) -> AnswerResponse:
    """Answer a question using hybrid retrieval, with citations or an abstention."""
    service = AnswerService(db)
    return service.answer(
        request_id=request_id_var.get(),
        question=request.question,
        top_k=request.top_k,
        filters=request.filters,
    )
