# Limitations & future work

## Honest scope statement

PolicyGraph is a **tested portfolio prototype**. It is **not production-ready**
and has **not** undergone security review, load testing, deployment, monitoring,
or operational validation. It must not be used for real insurance decisions,
coverage adjudication, or legal/financial advice.

## Known limitations

- **Synthetic data only.** No real customer, policyholder, health, financial, or
  personal data is ingested. Sample rules do not represent real insurance law or
  underwriting logic.
- **No OCR.** Scanned/image-only PDFs produce a warning and no text; OCR is out
  of v1 scope.
- **No real insurer integrations.** There is no connection to any production
  insurance system.
- **Local-first, single-node.** SQLite + Chroma + in-memory NetworkX; not
  designed for multi-tenant or high-concurrency use.
- **Answer quality depends on the configured LLM provider.** Without a provider
  key, answers abstain by design rather than fabricating text.
- **No authentication / multi-tenancy.** Not included in the first version.
- **Extraction is bounded** to an allow-list of entity/relationship types.
- **The API never returns** internal filesystem paths, stack traces, or secret
  values; errors use a stable sanitized envelope.

## Deliberate non-goals (v1)

MCP servers, multi-agent orchestration, authentication, payments, cloud
deployment, OCR, and production multi-tenancy are intentionally excluded and
documented as future extensions — not presented as completed capabilities.

## Future work

- OCR pipeline for scanned documents.
- Optional PostgreSQL and hosted graph/vector profiles.
- A learned reranker **only if** implemented and measured.
- Calibrated confidence estimates.
- Broader golden dataset with more conflict/ambiguity cases.
