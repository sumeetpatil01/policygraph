"""Unit tests for the Chroma-backed vector store."""

from __future__ import annotations

from pathlib import Path

from app.services.vector_store import ChromaVectorStore, build_chunk_metadata


def _store(path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(path, "policygraph_test")


def test_add_count_and_query(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.count() == 0

    store.add(
        ids=["c1", "c2"],
        embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        documents=["collision coverage", "roadside assistance"],
        metadatas=[
            build_chunk_metadata(
                document_id="DOC-1", chunk_index=0, page_number=1,
                source_name="a.txt", doc_type="policy",
            ),
            build_chunk_metadata(
                document_id="DOC-2", chunk_index=0, page_number=None,
                source_name="b.txt", doc_type="claim",
            ),
        ],
    )
    assert store.count() == 2

    matches = store.query(embedding=[1.0, 0.0, 0.0], top_k=2)
    assert matches
    assert matches[0].chunk_id == "c1"
    assert matches[0].document_id == "DOC-1"
    assert matches[0].page_number == 1
    assert matches[0].score >= matches[-1].score


def test_query_empty_index_returns_no_matches(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.query(embedding=[1.0, 0.0], top_k=3) == []


def test_metadata_filter(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.add(
        ids=["c1", "c2"],
        embeddings=[[1.0, 0.0], [1.0, 0.0]],
        documents=["policy text", "claim text"],
        metadatas=[
            build_chunk_metadata(
                document_id="D1", chunk_index=0, page_number=1,
                source_name="a", doc_type="policy",
            ),
            build_chunk_metadata(
                document_id="D2", chunk_index=0, page_number=1,
                source_name="b", doc_type="claim",
            ),
        ],
    )
    matches = store.query(embedding=[1.0, 0.0], top_k=5, where={"doc_type": "policy"})
    assert len(matches) == 1
    assert matches[0].document_id == "D1"


def test_delete_document(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.add(
        ids=["c1", "c2"],
        embeddings=[[1.0, 0.0], [0.0, 1.0]],
        documents=["a", "b"],
        metadatas=[
            build_chunk_metadata(document_id="D1", chunk_index=0, page_number=1, source_name="a"),
            build_chunk_metadata(document_id="D1", chunk_index=1, page_number=1, source_name="a"),
        ],
    )
    assert store.count() == 2
    assert store.delete_document("D1") == 2
    assert store.count() == 0


def test_reset_clears_store(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.add(
        ids=["c1"],
        embeddings=[[1.0, 0.0]],
        documents=["a"],
        metadatas=[build_chunk_metadata(document_id="D1", chunk_index=0, page_number=1, source_name="a")],
    )
    store.reset()
    assert store.count() == 0
