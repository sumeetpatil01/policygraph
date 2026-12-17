"""Load the versioned golden evaluation dataset."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import REPO_ROOT
from app.schemas.evaluation import EvalDataset

DEFAULT_DATASET_PATH = REPO_ROOT / "data" / "evaluation" / "golden_v1.json"


def load_dataset(path: str | Path | None = None) -> EvalDataset:
    """Load a golden dataset by path, or the default versioned dataset."""
    if path is None:
        target = DEFAULT_DATASET_PATH
    else:
        target = Path(path)
        if not target.is_absolute():
            target = REPO_ROOT / target
    if not target.exists():
        raise FileNotFoundError(f"Golden dataset not found at {target}")
    data = json.loads(target.read_text(encoding="utf-8"))
    return EvalDataset(**data)


def dataset_summary(dataset: EvalDataset) -> dict[str, object]:
    """Return counts and tag distribution for a dataset."""
    tag_counts: dict[str, int] = {}
    for case in dataset.cases:
        for tag in case.tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    return {
        "version": dataset.version,
        "name": dataset.name,
        "case_count": len(dataset.cases),
        "tag_counts": tag_counts,
    }
