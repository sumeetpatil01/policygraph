"""Write evaluation reports to JSON and CSV files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from app.core.config import REPO_ROOT
from app.schemas.evaluation import EvalRunDetail

DEFAULT_REPORT_DIR = REPO_ROOT / "data" / "evaluation" / "runs"

CSV_FIELDS = [
    "case_id",
    "tags",
    "expected_status",
    "predicted_status",
    "retrieval_recall",
    "retrieval_precision",
    "citation_count",
    "citation_precision",
    "citation_coverage",
    "answer_point_coverage",
    "abstained",
    "abstention_correct",
    "latency_ms",
    "error",
    "question",
]


def _fmt(value: object) -> str:
    return "" if value is None else str(value)


def write_report(run: EvalRunDetail, out_dir: str | Path | None = None) -> dict[str, str]:
    """Write the run summary+results as JSON and a case-level CSV."""
    directory = Path(out_dir) if out_dir is not None else DEFAULT_REPORT_DIR
    if not directory.is_absolute():
        directory = REPO_ROOT / directory
    directory.mkdir(parents=True, exist_ok=True)

    json_path = directory / f"eval_{run.run_id}.json"
    json_path.write_text(json.dumps(run.model_dump(), indent=2), encoding="utf-8")

    csv_path = directory / f"eval_{run.run_id}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for case in run.cases:
            writer.writerow(
                {
                    "case_id": case.case_id,
                    "tags": ";".join(case.tags),
                    "expected_status": case.expected_status,
                    "predicted_status": case.predicted_status,
                    "retrieval_recall": _fmt(case.retrieval_recall),
                    "retrieval_precision": _fmt(case.retrieval_precision),
                    "citation_count": case.citation_count,
                    "citation_precision": _fmt(case.citation_precision),
                    "citation_coverage": _fmt(case.citation_coverage),
                    "answer_point_coverage": _fmt(case.answer_point_coverage),
                    "abstained": case.abstained,
                    "abstention_correct": case.abstention_correct,
                    "latency_ms": case.latency_ms,
                    "error": _fmt(case.error),
                    "question": case.question,
                }
            )

    return {"json": str(json_path), "csv": str(csv_path)}
