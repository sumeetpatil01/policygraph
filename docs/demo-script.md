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

This script becomes fully executable once Phases 1–7 are complete. As of
Phase 0, steps 1 (status page) and 8 (tests) are runnable; the rest are planned.
