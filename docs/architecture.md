# Architecture

> PolicyGraph is a **local-first modular monolith**. It deliberately avoids
> microservices, message queues, Kubernetes, and hosted graph databases.

## Components

```text
React UI (Vite + TS)
   │  REST/JSON under /api/v1
   ▼
FastAPI app (app/main.py)
   ├── api/          route modules (health, documents, query, graph, evaluation)
   ├── core/         config, structured logging, error envelopes
   ├── schemas/      Pydantic request/response + domain models
   ├── services/     ingestion, chunking, embeddings, vector store, graph,
   │                 entity extraction, hybrid retrieval, answer generation,
   │                 citations
   ├── evaluation/   dataset, metrics, runner, report
   └── db/           SQLAlchemy models, session, repositories
```

## Request lifecycle

1. A request enters FastAPI; the `add_request_id` middleware assigns/echoes an
   `X-Request-ID` used in every log line.
2. Route handlers validate input with Pydantic and delegate to services.
3. Errors are converted to a stable JSON envelope by
   `app/core/errors.py` (no stack traces, paths, or secrets leak to clients).

## Data flow — ingestion (planned)

1. Validate extension, size, and file count.
2. Extract text page-by-page (PyMuPDF for PDF, plain read for TXT).
3. Normalize whitespace; drop empty pages.
4. Create chunks with `document_id`, `page_number`, `chunk_index`, `source_name`.
5. Embed chunks and upsert into Chroma.
6. Extract entities/relationships (LLM when configured; deterministic rules for
   known ID patterns), validate with Pydantic, persist with provenance.
7. Persist document metadata in SQLite; content hash deduplication.

## Data flow — question answering (planned)

1. Validate question + filters; detect explicit entity IDs.
2. Retrieve top-k chunks from Chroma.
3. Fetch related graph neighbors (bounded hops).
4. Merge/deduplicate evidence with provenance.
5. Apply an evidence threshold; abstain if insufficient.
6. Call the LLM with a compact, evidence-only prompt; require structured JSON.
7. Validate the response and every citation against retrieved evidence.
8. Return answer, citations, graph facts used, status, and latency metadata.

## Design decisions

| Decision | Rationale |
|---|---|
| NetworkX graph behind an interface | Simple, dependency-light; a Neo4j adapter can be added later. |
| Chroma persisted locally | Zero external services; reproducible for reviewers. |
| SQLite for metadata | Portable; PostgreSQL can become an optional profile later. |
| Provider adapters for LLM/embeddings | Vendor-neutral; `mock` only for tests; no fabricated answers. |
| Citations verified against evidence | Grounding is enforced in code, not left to model judgement alone. |

## Extension points

- Replace `graph_store` with a hosted graph database.
- Add a learned reranker (only if actually implemented and measured).
- Add OCR for scanned PDFs.
