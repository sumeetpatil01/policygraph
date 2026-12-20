# PolicyGraph

**Insurance document intelligence & knowledge graph platform** — a local-first
research/portfolio prototype that ingests fictional insurance documents, builds
a knowledge graph, and answers natural-language questions with **source-level
citations**.

> ⚠️ **All sample insurance data in this project is fictional / synthetic.**
> PolicyGraph is a **research and portfolio prototype**. It is **not** a real
> insurance decision system, does **not** make coverage determinations, and does
> **not** provide legal or financial advice.

---

## 1. Problem

Insurance operations teams work with many related documents — policy wording,
coverage schedules, claim forms, endorsements, vehicle records, and customer
correspondence. Searching text alone cannot answer relationship questions such
as *which claims belong to a policy* or *which coverage applies to a specific
insured vehicle*.

## 2. Solution

PolicyGraph accepts fictional PDF/TXT documents, extracts and chunks text,
indexes it for semantic retrieval, extracts structured entities/relationships
into a knowledge graph, and answers questions using **hybrid retrieval**
(vector search + graph traversal) with mandatory citations and honest
abstention when evidence is missing.

**Intended user:** a fictional insurance operations analyst who needs to find
information across policy and claims documents and understand how customers,
policies, vehicles, claims, and coverage relate.

## 3. Features & implementation status

| Feature | Status |
|---|---|
| Repo scaffold, config, structured logging, error envelopes | ✅ Implemented (Phase 0) |
| Health + system-status API | ✅ Implemented (Phase 0) |
| React UI shell + System Status page | ✅ Implemented (Phase 0) |
| Deterministic synthetic data generator | ✅ Implemented (Phase 1) |
| PDF/TXT ingestion, chunking, metadata, dedup | ✅ Implemented (Phase 1) |
| Embeddings + vector search (Chroma) | ✅ Implemented (Phase 2) |
| Entity/relationship extraction + knowledge graph | ✅ Implemented (Phase 3) |
| Hybrid RAG, grounded answers, citations, abstention | ✅ Implemented (Phase 4) |
| Golden-set evaluation harness (30+ cases) | ✅ Implemented (Phase 5) |
| Ask / Documents / Graph / Evaluation UI | ✅ Implemented (Phase 6) |
| Hardening, CI, docs, demo script | 🟡 In progress (Phase 7) |

This table is updated as each phase is completed and verified — no phase is
marked done until its tests/validation have actually been run.

## 4. Architecture

```text
        React UI (Vite + TS)   Upload · Ask · Explore · Evaluation · Status
                    │  REST / JSON  (/api/v1)
                    ▼
              FastAPI application
       routes · validation · error envelope · request IDs
                    │
   ┌────────────────┼─────────────────────────┐
   ▼                ▼                          ▼
Ingestion      Hybrid retrieval           Evaluation
PDF/text parse  vector + graph             golden dataset
chunk+metadata  rank + evidence            metrics + report
   │                │            │              │
   ▼                ▼            ▼              ▼
SQLite metadata  Chroma       NetworkX      Eval records
(docs/entities)  vectors      graph         (JSON/SQLite)
                    │
                    ▼
             LLM provider (optional)
             prompt + schema + grounded response
```

See [`docs/architecture.md`](docs/architecture.md) for details.

## 5. Tech stack

- **Backend:** Python 3.11+ (developed on 3.12), FastAPI, Pydantic v2,
  Uvicorn, SQLAlchemy 2.x + SQLite, PyMuPDF, sentence-transformers, ChromaDB,
  NetworkX, pytest/httpx, Ruff.
- **Frontend:** React + TypeScript + Vite.
- **Why:** a local-first modular monolith keeps the prototype reproducible and
  explainable without introducing microservices, queues, or hosted databases.

## 6. Repository structure

```text
policygraph/
├── backend/   FastAPI app, services, evaluation, tests, scripts
├── frontend/  React + TypeScript + Vite UI
├── data/      synthetic + evaluation data (generated outputs git-ignored)
├── docs/      architecture, data-model, evaluation methodology, demo, limitations
├── .github/   CI workflow
├── .env.example
└── README.md
```

## 7. Prerequisites

- Python 3.11+
- Node.js 20.19+ or 22.12+ (developed on 22.23) and npm
- Git

## 8. Backend — setup & run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item ..\.env.example .env      # edit values as needed (never commit .env)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API docs: <http://127.0.0.1:8000/docs>
- Health: `GET http://127.0.0.1:8000/api/v1/health`

### Generate & ingest synthetic demo data

From the `backend` directory (all data is fictional):

```powershell
.\.venv\Scripts\python.exe scripts\generate_demo_data.py   # writes data/synthetic/*.pdf|*.txt + manifest.json
.\.venv\Scripts\python.exe scripts\ingest_demo_data.py --reset
```

This creates 5 customers, 5 policies, 5 vehicles, 6 coverage types, 10 claims,
and 16 documents (4 PDF + 12 TXT) into a local SQLite database. Inspect results:

```powershell
curl http://127.0.0.1:8000/api/v1/documents
curl http://127.0.0.1:8000/api/v1/documents/DOC-5001/chunks
curl http://127.0.0.1:8000/api/v1/graph/entities/POL-1001
curl "http://127.0.0.1:8000/api/v1/graph/neighbors/CUST-0001?hops=2"
curl -X POST http://127.0.0.1:8000/api/v1/query -H "Content-Type: application/json" -d "{\"question\":\"What coverage is listed in policy POL-1001?\"}"
curl -X POST http://127.0.0.1:8000/api/v1/evaluation/run -H "Content-Type: application/json" -d "{}"
curl http://127.0.0.1:8000/api/v1/evaluation/runs
```


## 9. Frontend — setup & run

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173  (proxies /api to :8000)
```

Other commands: `npm run typecheck`, `npm run build`, `npm run preview`.

## 10. Configure the LLM provider (optional)

Copy `.env.example` to `.env` and set `LLM_PROVIDER`, `LLM_API_KEY`, and
`LLM_MODEL`. **Without a configured provider the app honestly reports that no
model is available and returns an insufficient-evidence response** instead of
fabricating answers. Ingestion, retrieval, graph exploration, and evaluation
plumbing still run. A `mock` provider exists for tests only.

### Embeddings

`EMBEDDING_PROVIDER` selects how chunks are vectorized:

- `auto` (default) — use `sentence-transformers` if installed, else the offline
  `hash` provider. This keeps the app working with no downloads.
- `sentence_transformers` — real local semantic embeddings. Install the optional
  extra (large download — CPU torch + model):
  `pip install -r requirements-embeddings.txt`
- `hash` — deterministic offline feature hashing (lexical baseline; used by
  tests/CI). Not a semantic model.
- `openai` — hosted embeddings (needs `EMBEDDING_API_KEY` or `LLM_API_KEY`).

Vectors are persisted locally in Chroma under `CHROMA_DIR`. The collection name
encodes the provider + dimension, so switching providers never mixes vectors.


## 11. Example questions

- *What coverage is listed in policy POL-1001?*
- *Which claims are associated with customer CUST-0001?*
- *Which policy covers vehicle VEH-3001?*
- *Summarize the deductible and exclusions in policy POL-1002. Cite the source.*
- *Does the uploaded evidence establish that claim CLM-2001 is covered?*
- *What information is missing to answer this question?*

## 12. Tests, lint, evaluation

```powershell
# backend
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .

# frontend
cd frontend
npm run typecheck
npm run build
```

Evaluation harness (Phase 5) will be runnable via
`backend/scripts/run_evaluation.py` and `POST /api/v1/evaluation/run`.

### Actual results (as of Phase 6)

- Backend tests: **97 passed** (`pytest`, run 2026-12-17); `ruff check .` → **All checks passed**.
- Frontend: `npm run typecheck` → **pass**; `npm run build` → **pass** (Vite 7, 33 modules).
- Synthetic dataset: 5 customers, 5 policies, 5 vehicles, 6 coverage types,
  10 claims, **16 documents** (4 PDF + 12 TXT) → **17 chunks / 17 vectors**;
  knowledge graph **29 entities / 43 relationships**.
- **Evaluation harness** (`python scripts/run_evaluation.py`, golden v1, 30 cases,
  embedding = sentence-transformers, LLM = `mock`, k=5):
  - Retrieval Recall@5 **0.771**, Precision@5 **0.173**
  - Entity extraction F1 **0.885** (P 0.793 / R 1.000)
  - Relationship extraction F1 **0.464** (P 0.302 / R 1.000)
  - Citation precision **0.792**, citation coverage **0.792**
  - Abstention accuracy **0.700**; latency mean 68 ms / p50 23 ms / p95 37 ms
  > ⚠️ Answer/citation/abstention numbers used the **mock** provider, so they are
  > **not** representative of a real LLM — the report records this explicitly.
  > Retrieval + extraction metrics are meaningful regardless of the LLM.
- UI: **Ask** (citations + graph facts + honest states), **Documents**, **Knowledge
  Graph**, **Evaluation**, **System Status** all implemented.
- Embeddings: default `auto` resolved to **sentence-transformers**
  (`all-MiniLM-L6-v2`, dim 384); tests use the offline `hash` provider.
- Server smoke test: `GET /api/v1/health` →
  `{"status":"ok","app":"PolicyGraph","version":"0.1.0"}`.

Evaluation metrics will be added here **only after the harness is actually
run**. No fabricated benchmark numbers are used anywhere in this repository.

## 13. Security & privacy

Synthetic data only; server-side generated filenames; upload type/size limits;
`.env` git-ignored; error messages sanitized (no stack traces/paths/secrets);
retrieved document text treated as untrusted (prompt-injection mitigation);
bounded graph traversal. See [`docs/limitations.md`](docs/limitations.md).

## 14. Limitations & future work

Synthetic data only; no OCR in v1 (scanned PDFs warn, not parsed); no real
insurer integrations; not a coverage-adjudication tool. Full list in
[`docs/limitations.md`](docs/limitations.md).

## 15. Acceptance checklist (v1)

| Requirement | Status |
|---|---|
| Backend starts from documented commands | ✅ |
| Frontend installs and builds from documented commands | ✅ |
| Synthetic data generator works deterministically | ✅ |
| PDF and TXT ingestion preserves page/chunk provenance | ✅ |
| Chunk metadata is stored and retrievable | ✅ |
| Embeddings and vector retrieval work (or missing setup explained) | ✅ |
| Entity and relationship schemas validate data | ✅ |
| Knowledge graph persists / reconstructs correctly | ✅ |
| Required graph queries work and are bounded | ✅ |
| Hybrid retrieval merges graph and vector evidence | ✅ |
| LLM response is structured and validated when a provider is configured | ✅ |
| Citations are checked against actual retrieved evidence | ✅ |
| Insufficient-evidence questions produce an abstention | ✅ |
| Prompt-injection examples do not override system instructions | ✅ |
| Golden evaluation dataset contains ≥30 labelled cases | ✅ (30) |
| Metrics are unit-tested and computed from actual run results | ✅ |
| Evaluation report includes configuration, sample count, failures | ✅ |
| UI supports upload, ask, citations, graph exploration, evaluation, status | ✅ |
| No secret is committed; `.env` is ignored | ✅ |
| Logs/errors do not expose secrets or filesystem paths | ✅ (source paths removed from API) |
| Backend tests run and results reported | ✅ (103 passed) |
| Frontend typecheck/build runs and results reported | ✅ |
| README and technical documentation complete | ✅ |
| Screenshots / demo materials show the working product | ⏳ Not captured (demo script provided) |
| Limitations documented honestly | ✅ |

## 16. License

MIT — see [`LICENSE`](LICENSE).

---

## Author

**Sumeet Patil**

- GitHub: [github.com/sumeetpatil01](https://github.com/sumeetpatil01)
- LinkedIn: [linkedin.com/in/sumeet-patil-2b70bb227](https://www.linkedin.com/in/sumeet-patil-2b70bb227)
- LeetCode: [leetcode.com/u/sumeetpatil01](https://leetcode.com/u/sumeetpatil01/)
- Portfolio: [sumeetpatil-portfolio](https://main--sumeetpatil-portfolio.netlify.app)
