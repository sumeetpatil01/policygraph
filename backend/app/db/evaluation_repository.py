"""Persistence for evaluation runs and their per-case results."""

from __future__ import annotations

import json

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import EvalCaseResultRow, EvalRunRow
from app.schemas.evaluation import (
    EvalCaseResult,
    EvalMetrics,
    EvalRunDetail,
    EvalRunSummary,
)


def _loads(raw: str | None, default: object) -> object:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


class EvaluationRepository:
    """CRUD operations for evaluation runs."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def count_runs(self) -> int:
        return int(self.db.execute(select(func.count(EvalRunRow.id))).scalar_one())

    def save_run(self, run: EvalRunDetail) -> None:
        """Persist a run summary and its case results."""
        self.db.add(
            EvalRunRow(
                run_id=run.run_id,
                dataset_version=run.dataset_version,
                provider=run.provider,
                embedding_provider=run.embedding_provider,
                embedding_model=run.embedding_model,
                model=run.model,
                k=run.k,
                sample_count=run.sample_count,
                created_at=run.created_at,
                commit=run.commit,
                metrics_json=json.dumps(run.metrics.model_dump()),
                notes_json=json.dumps(run.notes),
            )
        )
        for case in run.cases:
            self.db.add(
                EvalCaseResultRow(
                    run_id=run.run_id,
                    case_id=case.case_id,
                    result_json=json.dumps(case.model_dump()),
                )
            )
        self.db.commit()

    def list_runs(self, limit: int = 20, offset: int = 0) -> list[EvalRunSummary]:
        stmt = (
            select(EvalRunRow)
            .order_by(EvalRunRow.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return [self._row_to_summary(row) for row in self.db.execute(stmt).scalars().all()]

    def get_run(self, run_id: str) -> EvalRunDetail | None:
        row = self.db.execute(
            select(EvalRunRow).where(EvalRunRow.run_id == run_id)
        ).scalar_one_or_none()
        if row is None:
            return None
        case_rows = self.db.execute(
            select(EvalCaseResultRow)
            .where(EvalCaseResultRow.run_id == run_id)
            .order_by(EvalCaseResultRow.id)
        ).scalars().all()
        cases = [EvalCaseResult(**(_loads(r.result_json, {}) or {})) for r in case_rows]  # type: ignore[arg-type]
        summary = self._row_to_summary(row)
        return EvalRunDetail(**summary.model_dump(), cases=cases)

    def delete_run(self, run_id: str) -> bool:
        row = self.db.execute(
            select(EvalRunRow).where(EvalRunRow.run_id == run_id)
        ).scalar_one_or_none()
        if row is None:
            return False
        self.db.execute(delete(EvalCaseResultRow).where(EvalCaseResultRow.run_id == run_id))
        self.db.execute(delete(EvalRunRow).where(EvalRunRow.run_id == run_id))
        self.db.commit()
        return True

    @staticmethod
    def _row_to_summary(row: EvalRunRow) -> EvalRunSummary:
        metrics = EvalMetrics(**(_loads(row.metrics_json, {}) or {}))  # type: ignore[arg-type]
        notes = _loads(row.notes_json, []) or []
        return EvalRunSummary(
            run_id=row.run_id,
            dataset_version=row.dataset_version,
            provider=row.provider,
            embedding_provider=row.embedding_provider,
            embedding_model=row.embedding_model,
            model=row.model,
            k=row.k,
            sample_count=row.sample_count,
            created_at=row.created_at,
            commit=row.commit,
            metrics=metrics,
            notes=notes,  # type: ignore[arg-type]
        )
