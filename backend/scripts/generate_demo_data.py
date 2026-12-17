"""Generate the deterministic synthetic demo dataset as TXT and PDF files.

⚠️ All generated data is FICTIONAL. Do not ingest real personal data.

Usage (from the ``backend`` directory):
    python scripts/generate_demo_data.py
    python scripts/generate_demo_data.py --out data/synthetic --seed 1729
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make the ``app`` package importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT  # noqa: E402
from app.services.synthetic_dataset import (  # noqa: E402
    DATA_NOTICE,
    build_dataset,
    validate_dataset,
)


def _write_txt(path: Path, pages: list[str]) -> None:
    path.write_text("\n\n".join(pages) + "\n", encoding="utf-8")


def _write_pdf(path: Path, pages: list[str]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    for page in pages:
        pdf.setFont("Helvetica", 10)
        y = height - 50
        for line in page.split("\n"):
            pdf.drawString(40, y, line[:112])
            y -= 13
            if y < 50:
                pdf.showPage()
                pdf.setFont("Helvetica", 10)
                y = height - 50
        pdf.showPage()
    pdf.save()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic demo documents.")
    parser.add_argument("--out", default="data/synthetic", help="Output directory.")
    parser.add_argument("--seed", type=int, default=1729, help="Deterministic seed.")
    args = parser.parse_args()

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = (REPO_ROOT / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    dataset = build_dataset(seed=args.seed)
    problems = validate_dataset(dataset)
    if problems:
        print("DATASET VALIDATION FAILED:")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    manifest_docs = []
    pdf_count = txt_count = 0
    for doc in dataset.documents:
        target = out_dir / doc.filename
        if doc.filename.lower().endswith(".pdf"):
            _write_pdf(target, doc.pages)
            pdf_count += 1
        else:
            _write_txt(target, doc.pages)
            txt_count += 1
        manifest_docs.append(
            {
                "document_id": doc.document_id,
                "filename": doc.filename,
                "doc_type": doc.doc_type,
                "policy_id": doc.policy_id,
                "customer_id": doc.customer_id,
                "effective_date": doc.effective_date,
                "expiry_date": doc.expiry_date,
                "page_count": len(doc.pages),
            }
        )

    manifest = {
        "notice": DATA_NOTICE,
        "seed": args.seed,
        "counts": {
            "customers": len(dataset.customers),
            "policies": len(dataset.policies),
            "vehicles": len(dataset.vehicles),
            "coverages": len(dataset.coverages),
            "claims": len(dataset.claims),
            "documents": len(dataset.documents),
        },
        "documents": manifest_docs,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"Wrote {len(dataset.documents)} documents to {out_dir}")
    print(f"  PDF: {pdf_count}   TXT: {txt_count}")
    print(f"  manifest: {manifest_path}")
    print("Next: python scripts/ingest_demo_data.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
