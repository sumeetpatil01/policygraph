"""Configurable text chunking that preserves page-level provenance.

Chunking is performed per page so that every chunk keeps an exact
``page_number`` reference. Sizes are measured in characters with word-boundary
snapping and a configurable overlap.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class TextChunk:
    """A chunk produced from a single page of text."""

    page_number: int | None
    chunk_index: int
    text: str
    section_heading: str | None = None


def _looks_like_heading(line: str) -> bool:
    """Heuristic: short, no trailing period, title-ish line."""
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return False
    if stripped.endswith((".", ",", ";", ":")) and len(stripped.split()) > 6:
        return False
    return stripped[0].isupper()


def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Split ``text`` into overlapping chunks of ~``size`` characters.

    ``size`` must be positive. ``overlap`` is clamped to remain smaller than
    ``size`` so the splitter always progresses.
    """
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if overlap < 0:
        overlap = 0
    if overlap >= size:
        overlap = size // 4

    cleaned = " ".join(text.split())
    total = len(cleaned)
    chunks: list[str] = []
    start = 0
    while start < total:
        end = min(start + size, total)
        if end < total:
            next_space = cleaned.find(" ", end)
            if next_space != -1 and next_space - end < 40:
                end = next_space
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= total:
            break
        start = max(end - overlap, start + 1)
    return chunks


def chunk_pages(
    pages: list[tuple[int | None, str]],
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[TextChunk]:
    """Chunk a list of ``(page_number, text)`` pairs.

    ``chunk_index`` is a document-global counter; ``section_heading`` is taken
    from the first heading-looking line on the page, when present.
    """
    settings = get_settings()
    size = chunk_size or settings.chunk_size
    overlap_chars = settings.chunk_overlap if overlap is None else overlap
    if overlap_chars >= size:
        overlap_chars = max(0, size // 4)

    result: list[TextChunk] = []
    index = 0
    for page_number, page_text in pages:
        if not page_text or not page_text.strip():
            continue
        heading: str | None = None
        for line in page_text.splitlines():
            if _looks_like_heading(line):
                heading = line.strip()
                break
        for piece in split_text(page_text, size, overlap_chars):
            result.append(
                TextChunk(
                    page_number=page_number,
                    chunk_index=index,
                    text=piece,
                    section_heading=heading,
                )
            )
            index += 1
    return result
