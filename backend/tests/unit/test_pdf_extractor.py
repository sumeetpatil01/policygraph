"""Unit tests for PDF/TXT extraction."""

from __future__ import annotations

from io import BytesIO

import pytest
from app.services.pdf_extractor import (
    NO_TEXT_WARNING,
    SUPPORTED_EXTENSIONS,
    extract_text,
    normalize_text,
)
from reportlab.pdfgen import canvas


def _make_pdf(page_texts: list[str]) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    for text in page_texts:
        pdf.drawString(72, 720, text)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_supported_extensions() -> None:
    assert ".pdf" in SUPPORTED_EXTENSIONS
    assert ".txt" in SUPPORTED_EXTENSIONS


def test_extract_txt_single_page() -> None:
    result = extract_text("note.txt", b"Coverage: Collision\nDeductible: USD 500")
    assert result.page_count == 1
    assert result.pages[0].page_number == 1
    assert "Deductible" in result.pages[0].text
    assert result.is_empty is False


def test_extract_empty_txt_marks_empty() -> None:
    result = extract_text("empty.txt", b"   \n  \n")
    assert result.is_empty is True


def test_extract_pdf_preserves_page_count() -> None:
    data = _make_pdf(["PAGE ONE UNIQUE TEXT", "PAGE TWO UNIQUE TEXT"])
    result = extract_text("doc.pdf", data)
    assert result.page_count == 2
    assert len(result.pages) == 2
    assert "PAGE ONE" in result.pages[0].text
    assert "PAGE TWO" in result.pages[1].text


def test_extract_blank_pdf_warns_no_text() -> None:
    data = _make_pdf([""])
    result = extract_text("scan.pdf", data)
    assert result.is_empty is True
    assert NO_TEXT_WARNING in result.warnings


def test_unsupported_extension_raises() -> None:
    with pytest.raises(ValueError):
        extract_text("document.docx", b"data")


def test_normalize_collapses_extra_blank_lines() -> None:
    assert normalize_text("a\n\n\n\nb") == "a\n\nb"
    assert normalize_text("trailing spaces   \nkept") == "trailing spaces\nkept"
