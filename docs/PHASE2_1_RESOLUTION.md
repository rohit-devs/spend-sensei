# Phase 2.1 — Architecture Review Resolution

## Purpose and scope

This document records the resolution of findings in [PHASE2_REVIEW.md](./PHASE2_REVIEW.md) and the corresponding design changes in [PHASE2_ARCHITECTURE.md](./PHASE2_ARCHITECTURE.md). It is a documentation-only resolution: no application code, tests, source data, SQLite databases, CSVs, media, `.env`, or generated predictions were changed. Phase 3 was not started.

The source of truth remains the audited Phase 1 reports, [DECISION_RULES.md](./DECISION_RULES.md), and [dataset/output_json.md](../dataset/output_json.md). Where those sources do not settle semantics, this resolution defines a conservative fail-closed behavior and leaves the underlying ambiguity visible; it does not invent source facts.

## Finding-by-finding resolution

| Review ID | Severity | Resolution in the architecture | Disposition |
|---|---|---|---|
| C1 | Critical | Added an explicit aggregate constraint `sum_a x_(k,s,a) <= S_ks` for every request scope, separately from exact `(scope_id, ad_id)` pair caps and the request budget. Missing capacity is not unlimited; a candidate needs an explicit USD capacity. | Resolved in the mathematical model; source cap basis still gates allocations (see ambiguity register). |
| H1 | High | Split observed historical metrics from future response. Historical CPO is descriptive only. A future-response function exists only under a request-authorized projection/direct rule; projections remain `projected`. Defined supported objective forms, units, ratio positivity, deterministic tie-breaks, and withholding when the objective is unsupported. | Resolved as a design rule; requests without a supported forward allocation rule remain unallocatable. |
| H2 | High | Status is now assigned per metric, arm, and delivery. A pending secondary cannot downgrade a confirmed primary and vice versa. A full-arm pooled metric is pending if a required delivery is pending; confirmed subtotals are not represented as the full-arm result. | Resolved; internal comparison completeness remains distinct from metric status. |
| H3 | High | Specified required findings for analyzed comparisons: primary/secondary results for every arm, guardrail pass/fail, pending/unavailable results, relevant spend/outcomes or rate counts, and all delivery IDs. Added typed internal arm results, deterministic `finding` rendering, and independent validation. No undocumented JSON keys/statuses are added. | Resolved within published prose; incomplete comparison representation remains a contract ambiguity and fails closed. |
| H4 | High | Defined the zero-denominator case without division: a supported settled zero numerator can be retained as a confirmed zero count, while the percentage remains `null`/`unavailable` and `meets_limit=null`. A zero numerator over a positive denominator is a measured `0%`. | Operationally resolved conservatively; the source phrase “confirmed zero” still needs owner clarification if it intends a zero rate at denominator zero. |
| H5 | High | Made confirmed zero outcomes explicit: retain measured outcome count `0` and confirmed spend; CPO is `null` with `unavailable` status. Pending outcome counts remain `null`, never zero. Added corresponding validator/test acceptance requirements. | Resolved in the contract policy. |
| H6 | High | Made the audited null-settlement allowance an explicit policy: a non-null usable value reported by cutoff may be treated as settled when `settles_on` is null, unless other evidence says pending/incomplete. Null count/numerator is pending only when expected; otherwise unavailable. | Resolved as the default policy; case-level evidence may still establish a pending result. |
| H7 | High | Defined cap selection: require both effective and reporting dates by cutoff; select the greatest effective date; if reports at that date are semantically equivalent, use the latest as representative while retaining every ID. Conflicting reports at that date or a later-reported older-effective row are ambiguous and block funding. | Selector defined; historical correction/version semantics remain unresolved, so ambiguous cases fail closed. |
| M1 | Medium | Separated physical scope/ad eligibility, per-metric guardrail status, and allocation readiness. Missing evidence prevents readiness but is not called physical ineligibility. | Resolved. |
| M2 | Medium | Required a deterministic audit of all 14 real multi-delivery arm groups, recording deliveries, comparability, report state, pooling decision, and reason before enabling A/B conclusions. Tests must cover each distinct observed pattern. | Architecture requirement resolved; data-specific audit remains Phase 3 acceptance work and was not run here. |
| M3 | Medium | Multiple cutoff-visible reports for the same delivery/metric are neither summed nor presumed superseding. Without documented revision semantics, retain all IDs and return an internally incomplete/ambiguous result with no aggregate value; pending remains pending when established. | Resolved conservatively; source snapshot precedence remains unresolved. |
| M4 | Medium | Replaced the generic `c_i` term with dimensioned terms: signed contribution per qualifying unit, explicitly defined incentive per unit, projected units per USD, ad spend, and fixed fees only when the request defines them and avoids double-counting. | Resolved in the model; unsupported or mismatched units prohibit net-value optimization. |
| M5 | Medium | Required a separate validator implementation with independently expressed metric arithmetic and constraint checks. It may share raw schemas/source registry, but not writer metric/decision helpers; recompute from source rows. | Resolved as architecture requirement; implementation independence must be verified in Phase 3 review. |
| M6 | Medium | Replaced numeric/source-string scanning as semantic proof with deterministic rationale templates or claim-ID-linked prose validated against supported claims. | Resolved. |
| M7 | Medium | Corrected the large-data fallback: use indexed reads only when queries use an actual indexed key prefix; otherwise perform one-pass streaming/hash joins or build an ephemeral indexed copy. Never repeatedly scan unindexed join columns or alter source DBs. | Resolved. |
| M8 | Medium | Required actual provider, model snapshot/alias, API version, decoding parameters, prompt/schema versions, evidence/input hashes, cutoff, and usage metadata. Unavailable metadata is stated as unavailable; deterministic outputs must work model-off. | Resolved as requirement; runtime metadata availability remains environment-dependent. |
| M9 | Medium | Corrected cap sorting complexity to expected `O(L)` grouping plus `O(sum_p k_p log k_p)` per-pair sorting; per-candidate lookup remains `O(log k_i + v_i)` after indexing. | Resolved. |
| L1 | Low | Specified one append-only per-turn entry using exact `AGENTS.md` labels, UTF-8/LF, redaction, and omission of unavailable metadata placeholders. | Resolved. |
| L2 | Low | Required exact Decimal arithmetic from source values, no intermediate rounding, and no invented precision/rounding rule. Publication is blocked if required precision cannot be selected consistently with the contract. | Resolved conservatively; accepted output precision remains unspecified. |

### Complexity review disposition

The architecture retains the review's assessment that one-time indexed ingestion and evidence joins are expected linear in total source rows, with per-request work proportional to linked evidence/candidates. Hash lookups are explicitly expected-case, not deterministic worst-case. It now accounts for report/cap sorting separately and keeps MILP worst-case exponential. The larger-data plan no longer implies that primary-key reads accelerate unindexed joins.

## Deterministic guardrails and LLM boundary

The architecture now assigns all hard decisions to deterministic code: temporal eligibility, metric arithmetic/status, physical eligibility, secondary limits, scope/ad caps, allocation readiness, A/B pooling, budget conservation, and validation. An LLM can interpret constrained language or paraphrase verified claims, but cannot create metrics/evidence IDs, select a cap, mark a guardrail passed, pool reports, set allocation amounts, or override validation. Model failure or disabled access cannot change deterministic results.

## Remaining source and contract ambiguities

These are deliberately not “resolved” by assumption. Until authoritative source semantics or owner clarification are available, the architecture's fail-closed behavior applies:

1. **Cap accounting basis:** Scope limits are placement caps and are applied to aggregate new allocations. Some ad-limit reasons describe additional spend, but not every cap explicitly says whether it is incremental or cumulative. Do not subtract historical spend or treat conflicting cap bases as interchangeable without an explicit period/basis.
2. **Cap revisions:** SQLite does not declare revision/supersession semantics. The effective-date/report-date selector above is a deterministic policy; a later-reported older-effective row is ambiguous and blocks that pair.
3. **`remaining_capacity`:** Declared `INTEGER`, but unit is undocumented; never use as USD absent a definition.
4. **Report snapshots:** Multiple report dates may be revisions or separate observations. Do not sum or choose the latest until the source defines semantics; preserve IDs and mark the affected metric unavailable/incomplete.
5. **Null counts/numerators:** The databases do not encode a universal pending reason. Use pending only where the request/report establishes an expected result; otherwise unavailable. Null is never zero.
6. **Zero denominator exception:** A settled zero numerator remains a zero count, but its rate is undefined. Whether the source's “confirmed zero” intends a special reported rate is unresolved; current policy emits no rate and no pass/fail.
7. **Incomplete A/B output:** The published comparison contract has no explicit `incomplete`/`incomparable` status and stores findings as prose. Keep completeness internal, render only supported findings deterministically, do not add an undocumented status/key, and omit a finding when its required content would misrepresent incomplete evidence.
8. **Nested JSON exactness:** `output_json.md` is prose/examples, not a closed schema. Optional/additional keys, exact precision, and some nested required-field details remain unspecified. Validate documented requirements without rejecting undocumented optional shapes.
9. **Identifier namespaces:** Exact accepted source-ID forms for brief/media references are not fully formalized. Use only actual source identifiers/locators accepted by the submission contract; never synthesize IDs.
10. **Projection and window formulas:** `projected` and `partial_window` have no universal formula/window completion rule. Emit only with explicit request/evidence support.
11. **A/B data-specific classification:** All 14 groups must be checked against actual rows before enabling pooling. This resolution establishes the procedure but makes no claim that any real group is poolable.
12. **Currency output precision:** Compute from original decimal text with `Decimal`; do not round intermediates. Output rounding remains subject to contract clarification.
13. **Model metadata:** Pin/record available model/API/decoding metadata; unavailable runtime fields must remain explicitly unavailable, not guessed.

## Phase 3 gates

Before any allocation implementation is enabled:

- Add focused tests for aggregate scope caps across multiple ads; exact pair caps; request budget conservation; missing/ambiguous cap behavior; and all cap-date boundaries.
- Audit all 14 multi-delivery arm groups and test every observed pattern. Verify metric statuses independently and prevent snapshot double-counting.
- Test null settlement, explicit pending null counts, unavailable null counts, measured zero outcomes, secondary zero numerator with positive denominator, zero denominator, and pending-secondary/confirmed-primary cases.
- Validate the documented comparison finding content for each arm and confirm all source IDs/delivery IDs resolve and support each claim.
- Prove the output validator uses independent arithmetic/constraint logic; test that writer defects are detected.
- Verify model-off deterministic behavior and claim-linked rationale fallback.
- Do not fund any case whose projection/objective, cap basis, report snapshot, or required evidence is unresolved.

## Review recommendation

**Request a second independent review before Phase 3.** The Critical/High findings now have explicit design corrections, but several source ambiguities remain intentionally gated. The reviewer should verify that the amended architecture is consistent with the source contracts, that no ambiguous case can pass allocation readiness, and that the Phase 3 prompt/tests preserve the stated fail-closed behavior. This document does not approve starting Phase 3 by itself.
