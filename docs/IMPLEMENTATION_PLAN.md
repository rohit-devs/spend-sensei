# Implementation Plan

## Architecture

```text
src/
  main.py                         # entry point and full-run orchestration
  config.py                       # paths, model settings, cache/API controls
  agents/
    orchestrator.py               # request loop and stage coordination
    request_agent.py              # CSV parsing and request interpretation
    evidence_agent.py             # scoped, as-of retrieval
    decision_agent.py             # eligibility, metrics, ranking, allocation
    creative_agent.py             # selective copy/image/video evidence
  tools/
    database.py                   # read-only SQLite connections and schema checks
    retrieval.py                  # joins and source-ID trace
    metrics.py                    # outcome, secondary, and net-value calculations
    creative_inspector.py         # asset lookup and selective image/video sampling
  optimizer/
    budget_optimizer.py           # bounded allocation/ranking
    constraints.py                # eligibility and cap enforcement
  output/
    schema.py                     # Pydantic JSON/CSV schemas
    generator.py                  # compact valid JSON and 500-row CSV
  evaluation/
    evaluator.py                  # evidence, reasoning, decision checks
tests/                            # focused unit/integration tests
```

Keep the `dataset/` directory read-only. Implement only after the audit documents are accepted.

## Phase 1 — ingestion and catalog

1. Add strict CSV/Pandas ingestion for both scored and sample requests.
2. Implement read-only SQLite connection discovery and table/column validation.
3. Load and index 30 briefs by campaign ID.
4. Build an ad/media catalog and verify `ads.media_path` existence without opening every asset.
5. Validate the 500 unique case IDs and required output header.

Exit checks:
- 500 requests load.
- 500 unique case IDs.
- Each request has a known campaign brief.
- No missing required source file or malformed request field.
- Existing dataset files remain unchanged.

## Phase 2 — evidence retrieval and metrics

1. Join request -> scope -> delivery -> ad.
2. Join delivery -> outcome, secondary, AB, and video records.
3. Filter all records by `as_of`, settlement, effective, and report dates.
4. Retrieve ad limits for exact scope/ad pairs.
5. Implement status-aware outcome and secondary calculations.
6. Implement net-value and block/projected formulas only from request fields/question terms.

Exit checks:
- Pending/future settlements are never confirmed.
- No evidence after `as_of`.
- Zero-denominator values are unavailable.
- Historical CPO is spend divided by exact success-event count.
- Secondary rate uses numerator/denominator and operator.

## Phase 3 — eligibility and constraints

1. Filter scope eligibility and incompatible dimensions.
2. Apply scope and ad limits with effective/report dates.
3. Reject confirmed secondary failures.
4. Mark pending/unavailable secondary evidence as non-confirmatory.
5. Add block-size/no-partial-block rules and remaining-budget calculations.

Exit checks:
- No ineligible allocation.
- No cap or budget violation.
- One allocation can be split across approved placements where supported.
- Unsupported budget remains unallocated.

## Phase 4 — decision optimizer

1. Rank eligible candidates by the request objective.
2. Support `cost_per_outcome`, `net_value`, and `max_confirmed_outcomes`.
3. Use a bounded optimizer only when allocation constraints need it; otherwise deterministic ranking is sufficient.
4. Keep the decision trace for every considered candidate.

Exit checks:
- Allocation plus unallocated equals request budget.
- Deterministic reruns produce the same plan under identical inputs.

## Phase 5 — creative intelligence and comparisons

1. Reconcile actual ad copy/media with request-specific questions.
2. Inspect relevant assets only.
3. Use image or sampled video review only for requested/relevant creative decisions.
4. Parse completed AB arms and isolate changed elements safely.
5. Generate proposed tests with exact varied/held-fixed fields and any request-supplied cost/deadline.

Exit checks:
- Every asset/citation exists.
- Video timestamps are inside the linked original.
- No causal claim exceeds the AB isolation.

## Phase 6 — output, validation, and evaluation

1. Implement Pydantic models for JSON array objects.
2. Generate compact single-line JSON with `null` and numeric zero status semantics.
3. Write exactly 500 CSV records and required header.
4. Build independent validation for IDs, columns, JSON, budget, eligibility, evidence IDs, and secondary limits.
5. Build evaluator verdicts for all scored cases.

Exit checks:
- 500 unique rows.
- 8 exact columns.
- Valid JSON arrays in all JSON cells.
- Budget conservation.
- No unsupported source IDs.
- All critical tests pass.

## Testing priority

- CSV 500-row and sample coverage.
- Pending outcome/secondary not confirmed.
- Evidence after `as_of` excluded.
- Secondary `<=` and `>=` boundaries.
- Scope/ad-limit/cap/eligibility checks.
- Budget conservation and complete-block logic.
- CPO denominator and net-value calculations.
- AB arm and video timestamp validity.
- Missing DB/table/asset/report and malformed record fail safely.
