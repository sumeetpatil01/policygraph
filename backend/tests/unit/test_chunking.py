"""Unit tests for the chunker."""

from __future__ import annotations

import pytest
from app.services.chunking import chunk_pages, split_text


def test_split_text_invalid_size_raises() -> None:
    with pytest.raises(ValueError):
        split_text("hello world", 0, 0)


def test_split_text_produces_multiple_chunks() -> None:
    text = " ".join(f"word{i}" for i in range(300))
    chunks = split_text(text, size=120, overlap=20)
    assert len(chunks) >= 3
    # Every chunk should be within a reasonable bound of the target size.
    assert all(len(chunk) <= 160 for chunk in chunks)


def test_chunk_pages_preserves_page_numbers_and_index_order() -> None:
    pages = [(1, "Page one content. " * 30), (2, "Page two content. " * 30)]
    chunks = chunk_pages(pages, chunk_size=120, overlap=20)
    assert {chunk.page_number for chunk in chunks} == {1, 2}
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_chunk_pages_skips_blank_pages() -> None:
    chunks = chunk_pages([(1, "   "), (2, "Real text on page two")], chunk_size=200, overlap=10)
    assert len(chunks) == 1
    assert chunks[0].page_number == 2


def test_chunk_pages_detects_section_heading() -> None:
    chunks = chunk_pages([(1, "COVERAGES\nCollision deductible is USD 500.")], chunk_size=500, overlap=50)
    assert chunks
    assert chunks[0].section_heading == "COVERAGES"
