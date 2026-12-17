"""Run the golden-set evaluation from the command line.

Usage (from the ``backend`` directory):
    python scripts/run_evaluation.py
    python scripts/run_evaluation.py --top-k 5 --no-save
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.evaluation_repository import EvaluationRepository  # noqa: E402
from app.db.session import get_session_factory, init_db  # noqa: E402
from app.evaluation.dataset import dataset_summary, load_dataset  # noqa: E402
from app.evaluation.report import write_report  # noqa: E402
from app.evaluation.runner import EvaluationRunner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the PolicyGraph golden-set evaluation.")
    parser.add_argument("--dataset", default=None, help="Path to a golden dataset JSON.")
    parser.add_argument("--top-k", type=int, default=None, help="Retrieval k.")
    parser.add_argument("--no-save", action="store_true", help="Do not persist or write reports.")
    args = parser.parse_args()

    dataset = load_dataset(args.dataset)
    print("dataset:", json.dumps(dataset_summary(dataset)))

    init_db()
    session = get_session_factory()()
    try:
        run = EvaluationRunner(session, dataset, top_k=args.top_k).run()
        if not args.no_save:
            EvaluationRepository(session).save_run(run)
            paths = write_report(run)
            print("report:", paths)
    finally:
        session.close()

    print("\nmetrics:")
    print(json.dumps(run.metrics.model_dump(), indent=2))

    failures = [
        case
        for case in run.cases
        if not case.abstention_correct
        or (case.answer_point_coverage is not None and case.answer_point_coverage < 1.0)
        or case.error
    ]
    print(f"\nfailure_examples: {len(failures)} of {len(run.cases)}")
    for case in failures[:8]:
        print(
            f"  {case.case_id} expected={case.expected_status} got={case.predicted_status} "
            f"recall={case.retrieval_recall} coverage={case.answer_point_coverage} "
            f"error={case.error}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
