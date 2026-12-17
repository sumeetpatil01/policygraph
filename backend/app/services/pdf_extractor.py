"""Text extraction for supported upload formats (PDF, TXT).

Page boundaries are preserved so downstream chunking can attach an exact
``page_number`` to every passage. Scanned/image-only PDFs (no extractable
text) are reported with a warning rather than failing silently. OCR is out of
scope for v1.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import fitz  # PyMuPDF

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".txt"})
NO_TEXT_WARNING = (
    "No extractable text found. This PDF may be scanned/image-only; OCR is not "
    "supported in v1."
)


@dataclass(frozen=True)
class ExtractedPage:
    """A single page of extracted text."""

    page_number: int
    text: str


@dataclass
class ExtractionResult:
    """Result of extracting text from a document."""

    pages: list[ExtractedPage] = field(default_factory=list)
    page_count: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not any(page.text.strip() for page in self.pages)

    @property
    def total_characters(self) -> int:
        return sum(len(page.text) for page in self.pages)


def normalize_text(text: str) -> str:
    """Light whitespace normalization that preserves headings/tables."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    # Collapse runs of 3+ blank lines down to a single blank line.
    out: list[str] = []
    blank_run = 0
    for line in lines:
        if line.strip() == "":
            blank_run += 1
            if blank_run > 1:
                continue
        else:
            blank_run = 0
        out.append(line)
    return "\n".join(out).strip()


def _extract_pdf(content: bytes) -> ExtractionResult:
    result = ExtractionResult()
    with fitz.open(stream=content, filetype="pdf") as pdf:
        result.page_count = pdf.page_count
        for index in range(pdf.page_count):
            page = pdf.load_page(index)
            text = normalize_text(page.get_text("text"))
            # Keep empty pages out of the page list but retain the true count.
            if text:
                result.pages.append(ExtractedPage(page_number=index + 1, text=text))
    if result.is_empty:
        result.warnings.append(NO_TEXT_WARNING)
    return result


def _extract_txt(content: bytes) -> ExtractionResult:
    text = content.decode("utf-8", errors="replace")
    normalized = normalize_text(text)
    result = ExtractionResult()
    if normalized:
        result.pages.append(ExtractedPage(page_number=1, text=normalized))
        result.page_count = 1
    else:
        result.page_count = 0
        result.warnings.append("The uploaded text file is empty.")
    return result


def extract_text(filename: str, content: bytes) -> ExtractionResult:
    """Dispatch extraction based on the file extension.

    Raises ``ValueError`` for unsupported extensions; callers should validate
    the extension before calling this function.
    """
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return _extract_pdf(content)
    if lower.endswith(".txt"):
        return _extract_txt(content)
    raise ValueError(f"Unsupported file extension for {filename!r}")
