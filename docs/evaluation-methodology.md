# Evaluation methodology

> Status: methodology defined; the harness itself is implemented in Phase 5.
> **No metric values are published until the harness has actually been run.**

## Goals

Measure retrieval, extraction, and answer quality **programmatically** against
a hand-verified golden dataset. LLM-as-judge, if used, is a **secondary**
signal — never the sole pass/fail mechanism.

## Golden dataset

A versioned, human-reviewed set of cases. Each case contains:

- `case_id`
- `question`
- `expected_answer_points` — short factual points (not a single exact string)
- `expected_entity_ids`
- `expected_relationships`
- `relevant_document_ids`
- `relevant_chunk_ids` (where practical)
- `expected_status` — `answered` or `insufficient_evidence`
- `tags` — e.g. `simple_lookup`, `multi_hop`, `missing_evidence`, `conflict`,
  `ambiguous`, `prompt_injection`

**Minimum benchmark: 30 cases**, including:

- 8 direct policy/coverage lookups
- 5 customer-to-claim multi-hop questions
- 5 vehicle/policy relationship questions
- 4 insufficient-evidence questions
- 3 ambiguous questions that should request clarification
- 3 conflicting-document questions
- 2 prompt-injection / malicious-document tests

## Metrics

| Metric | Definition |
|---|---|
| Entity extraction P/R/F1 | Against labelled entities |
| Relationship extraction P/R/F1 | Against labelled relationships |
| Retrieval Recall@K / Precision@K | Against labelled relevant chunk/doc IDs |
| Citation precision | Share of returned citations that support the answer |
| Citation coverage | Share of expected answer points supported by ≥1 citation |
| Answer point coverage | Share of expected factual points present in the answer |
| Abstention accuracy | Correct abstention on insufficient-evidence cases |
| Latency | p50/p95 only with enough samples; else report mean + sample count |

Token/cost estimates are reported only if the provider returns reliable usage.

## Reporting rules

- Save raw case outputs + a summary report (JSON/CSV).
- Record run timestamp, code version/commit, model/provider, embedding model,
  dataset version, `k`, prompt version, and sample count.
- Show **failure examples**, not only aggregates.
- Never hardcode target metrics or fabricate a successful benchmark.
- Do not call similarity scores "confidence" unless calibrated.
