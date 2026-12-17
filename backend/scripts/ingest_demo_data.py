"""Ingest generated synthetic documents into the local database.

Reads the manifest produced by ``generate_demo_data.py`` and runs each file
through the ingestion pipeline (extract -> chunk -> persist, with dedup).

Usage (from the ``backend`` directory):
    python scripts/generate_demo_data.py
    python scripts/ingest_demo_data.py [--reset]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT, get_settings  # noqa: E402
from app.db.repositories import DocumentRepository  # noqa: E402
from app.db.session import get_session_factory, init_db  # noqa: E402
from app.services.ingestion import IngestionService  # noqa: E402


def _resolve_dir(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (REPO_ROOT / path).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest synthetic demo documents.")
    parser.add_argument("--dir", default="data/synthetic", help="Directory with manifest.json.")
    parser.add_argument("--reset", action="store_true", help="Delete the SQLite DB first.")
    args = parser.parse_args()

    data_dir = _resolve_dir(args.dir)
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"No manifest found at {manifest_path}. Run generate_demo_data.py first.")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if args.reset:
        db_file = get_settings().data_path / "policygraph.db"
        if db_file.exists():
            db_file.unlink()
            print(f"Removed existing database {db_file}")

    init_db()
    session = get_session_factory()()
    service = IngestionService(session)

    tally: Counter[str] = Counter()
    try:
        for entry in manifest["documents"]:
            file_path = data_dir / entry["filename"]
            if not file_path.exists():
                print(f"  !! missing file {file_path}")
                continue
            result = service.ingest_bytes(
                filename=entry["filename"],
                content=file_path.read_bytes(),
                doc_type=entry.get("doc_type", "other"),
                policy_id=entry.get("policy_id"),
                customer_id=entry.get("customer_id"),
                effective_date=entry.get("effective_date"),
                expiry_date=entry.get("expiry_date"),
                document_id=entry["document_id"],
            )
            tally[result.status] += 1
            print(f"  {result.document_id} {result.status:10s} chunks={result.chunk_count}")
    finally:
        session.close()

    print("\nIngestion summary:")
    for status, count in sorted(tally.items()):
        print(f"  {status}: {count}")
    print(f"  total documents in DB: {repo_count()}")
    return 0


def repo_count() -> int:
    session = get_session_factory()()
    try:
        return DocumentRepository(session).count_documents()
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
