"""Evaluation endpoints: run the golden set and inspect past runs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.evaluation_repository import EvaluationRepository
from app.db.session import get_db
from app.evaluation.dataset import load_dataset
from app.evaluation.report import write_report
from app.evaluation.runner import EvaluationRunner
from app.schemas.evaluation import EvalRunDetail, EvalRunListResponse, EvalRunSummary

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


class EvalRunRequest(BaseModel):
    """Optional parameters for an evaluation run."""

    dataset_path: str | None = Field(default=None, description="Path to a golden dataset JSON.")
    top_k: int | None = Field(default=None, ge=1, le=50)


@router.post("/run", response_model=EvalRunSummary, summary="Run the golden-set evaluation")
def run_evaluation(
    request: EvalRunRequest | None = None, db: Session = Depends(get_db)
) -> EvalRunSummary:
    """Run the evaluation synchronously, persist it, and write JSON/CSV reports."""
    dataset = load_dataset(request.dataset_path if request else None)
    runner = EvaluationRunner(db, dataset, top_k=request.top_k if request else None)
    run = runner.run()
    EvaluationRepository(db).save_run(run)
    write_report(run)
    return run


@router.get("/runs", response_model=EvalRunListResponse)
def list_runs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> EvalRunListResponse:
    """List persisted evaluation runs (most recent first)."""
    repo = EvaluationRepository(db)
    return EvalRunListResponse(
        total=repo.count_runs(), runs=repo.list_runs(limit=limit, offset=offset)
    )


@router.get("/runs/{run_id}", response_model=EvalRunDetail)
def get_run(run_id: str, db: Session = Depends(get_db)) -> EvalRunDetail:
    """Return one evaluation run with its per-case results."""
    run = EvaluationRepository(db).get_run(run_id)
    if run is None:
        raise NotFoundError(f"Evaluation run '{run_id}' was not found.")
    return run
