# Demo script (3–5 minutes)

1. Open the app and state clearly: **all data is synthetic; this is a research
   prototype, not for real insurance decisions.**
2. Ingest a policy PDF/TXT and show the document metadata and chunk references.
3. Ask a direct question, e.g. *"What deductible is listed in policy
   POL-1001?"* — show the cited source filename/page/chunk.
4. Ask a relationship question, e.g. *"Which claims are associated with
   customer CUST-0001?"* — show the graph traversal results.
5. Ask an unanswerable question and demonstrate the clear
   **insufficient-evidence** response.
6. Open the graph view and inspect a customer → policy → vehicle → claim path.
7. Run the evaluation suite and explain the **actual** metrics, sample count,
   and one failure case.
8. Show the tests passing and describe one engineering trade-off or limitation.

> Never demo fabricated scores or fake "live" system activity. Only present
> values produced by actually running the code.

## Status

All steps above are runnable as of Phase 7: the UI provides upload, ask with
citations, graph exploration, evaluation, and system status; the backend exposes
`/documents`, `/query`, `/graph`, and `/evaluation` endpoints.

Only demonstrate values produced by actually running the code — never fabricated
scores or fake "live" activity.
