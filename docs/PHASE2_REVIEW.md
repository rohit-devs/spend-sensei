# Phase 2 Independent Architecture Review

## Executive verdict

**APPROVE WITH CONDITIONS. Do not start Phase 3 implementation until the Critical and High findings below are addressed in a revised architecture or explicitly resolved by the project owner.**

The architecture is grounded in the audited dataset and gets several important foundations right: source databases remain read-only; tables are indexed in memory instead of rescanned for each request; evidence IDs and cutoff dates are treated as first-class; A/B arms are grouped by `(comparison_id, arm_id)` with all delivery IDs retained; pending evidence is not silently made zero; and output is supposed to be independently validated. Its complexity estimates are broadly reasonable for a one-time in-memory catalog build and 500 requests.

However, the written allocation constraints do not enforce a scope-wide cap across multiple candidate ads, the objective equations do not define a safe and mathematically complete allocation for historical-only evidence, and several report-status/A-B aggregation statements can collapse distinct metric statuses. The comparison output section also omits requirements explicitly stated in the authoritative JSON guide. These issues can produce a budget- or contract-invalid result, or unsupported outcome claims. The architecture itself also leaves cap-version precedence and report-snapshot semantics unresolved; the design correctly notices these uncertainties, but implementation must not proceed by guessing.

This review audited the actual target and its source contracts; it did not modify the target, run tests, inspect secrets, or run the scored pipeline.

## Findings

### Critical

#### C1 — Scope cap is modeled per candidate, not across all ads in the scope

**Evidence:** The architecture's core model gives each candidate only `0 <= x_i <= U_i * e_i` and defines `U_i` using the scope cap at [PHASE2_ARCHITECTURE.md, Allocation model](./PHASE2_ARCHITECTURE.md#allocation-model). A scope is shared by multiple campaign ads; the Phase 1 audit records 3,956 request/ad combinations and multiple deliveries within a scope ([PHASE1_RELATIONSHIP_MAP.md](./PHASE1_RELATIONSHIP_MAP.md)). The source describes `case_scopes.max_spend_usd` as a scope/placement cap ([DECISION_RULES.md, Eligibility](./DECISION_RULES.md#2-eligibility)).

**Impact:** If each ad candidate receives the full scope cap as its individual `U_i`, the sum allocated to several ads in the same scope can exceed the scope's cap while every per-candidate check passes.

**Required correction:** For request `k`, enforce the shared cap explicitly:

```text
sum(a in eligible ads for scope s) x[k,a,s] <= scope_cap[k,s]
```

Keep the exact `(scope_id, ad_id)` ad-limit cap as a separate per-pair bound:

```text
x[k,a,s] <= ad_pair_cap[k,a,s]
```

Apply the global request budget across all candidates. Define how a scope cap and an ad-pair cap combine only after their incremental/total meanings are resolved. Add a test with at least two ads sharing a scope that would individually fit but jointly breach the scope cap.

### High

#### H1 — Historical efficiency is not a specified marginal response model; the stated objectives are incomplete

**Evidence:** `r_i` is called a “supported marginal qualifying-outcome rate,” but no derivation or evidence threshold for a *future marginal* rate is given ([PHASE2_ARCHITECTURE.md, Allocation model](./PHASE2_ARCHITECTURE.md#allocation-model)). The architecture itself acknowledges that historical spend/outcome ratio is not automatically a marginal future response curve, while the source rules define CPO as historical and permit projections from that ratio only when projection formulas are supplied ([PHASE2_ARCHITECTURE.md, Risks / unresolved decisions](./PHASE2_ARCHITECTURE.md#risks-unresolved-decisions-and-design-gates); [DECISION_RULES.md, Primary objectives](./DECISION_RULES.md#3-primary-objectives)).

The “max confirmed outcomes” objective `maximize sum_i r_i*x_i` would estimate future results from spend. Those results are projections, not confirmed outcomes. The CPO ratio can also be undefined when no outcomes are forecast and indifferent to allocation size for constant rates; allowing `u` does not provide a complete tie-break or spend-amount policy. The net-value expression `(v_i*r_i - c_i)*x_i` does not define the units or provenance of `c_i`, and the request's signed outcome contribution may be per qualifying unit, not per dollar.

**Impact:** The optimizer could label a projected response as confirmed, invent a coefficient, compare incompatible rates, or return an arbitrary partial allocation under a ratio objective.

**Required correction:** Define separate observed metrics and planning assumptions. Historical CPO must remain `historical spend / confirmed qualifying outcomes`. A future outcome rate must be explicitly request/evidence-authorized and reported as `projected`; otherwise the engine must use a documented deterministic rule based on observed evidence or leave unsupported spend unallocated. Specify a valid tie-break and what amount to allocate for CPO when the user gives no utilization/target rule. Define net-value units and separate per-outcome costs from per-dollar costs. Do not call a modelled future result “confirmed.”

#### H2 — A pending component can incorrectly downgrade an otherwise confirmed metric

**Evidence:** A/B guidance says if “a component is pending,” do not claim a fully confirmed pooled result and return incomplete/pending ([PHASE2_ARCHITECTURE.md, Multi-delivery A/B arm aggregation](./PHASE2_ARCHITECTURE.md#multi-delivery-ab-arm-aggregation)). The source output contract reports **primary and secondary metrics per arm**, with separate statuses and pending results ([output_json.md, comparisons_json](../dataset/output_json.md#comparisons_json)); the Phase 1 rules likewise distinguish outcome and secondary status ([DECISION_RULES.md, Evidence status](./DECISION_RULES.md#7-evidence-status)).

**Impact:** A pending secondary report for one delivery could incorrectly make a settled primary outcome count/CPO pending, or a pending primary count could incorrectly erase a confirmed secondary rate. A/B evidence does not have one global status.

**Required correction:** Aggregate and assign status independently for each metric, each arm, and each delivery. Preserve a confirmed primary result when only the secondary is pending (and vice versa). A comparison may be incomplete overall, but must still expose independently confirmed metric results and identify only the pending component. Add tests for both directions and for mixed delivery statuses.

#### H3 — `comparisons_json` contract requirements are missing from the architecture's required output

**Evidence:** [output_json.md, comparisons_json](../dataset/output_json.md#comparisons_json) explicitly requires a completed finding to report primary and secondary results for each arm, which arms met the limit, which results are pending, and spend/qualifying outcomes or rate counts as needed. The architecture's output table only requires an analyzed status, comparison ID, and a finding; its validator checks the existence of comparison IDs/arms and constituent deliveries but does not check the required per-arm result content ([PHASE2_ARCHITECTURE.md, Output contract and independent validation](./PHASE2_ARCHITECTURE.md#output-contract-and-independent-validation)).

**Impact:** A syntactically valid comparison can omit the evidence needed to verify the finding while still passing the proposed validator.

**Required correction:** Specify conditional per-arm result content in `finding` or a typed nested structure without inventing fields not in the published contract. Independently validate the presence and evidence support of per-arm primary/secondary results, limit pass/fail, pending status, and relevant spend/counts. Cover both single- and multi-delivery arms.

#### H4 — Null/zero-denominator secondary rule conflicts with the source decision rule

**Evidence:** The architecture states the secondary denominator “must be positive” ([PHASE2_ARCHITECTURE.md, Temporal and report status policy](./PHASE2_ARCHITECTURE.md#temporal-and-report-status-policy)). The authoritative project rule says denominator zero or missing numerator is unavailable **unless a recorded settled zero numerator supports a confirmed zero** ([DECISION_RULES.md, Secondary metrics](./DECISION_RULES.md#4-secondary-metrics)).

**Impact:** A valid settled zero observation could be rejected, or a zero denominator could be misreported as a measured zero rate. The source rule itself needs its exception interpreted precisely.

**Required correction:** Implement the source rule literally with a focused decision table. Do not divide by zero. Distinguish a settled measured-zero numerator case from a mathematically undefined rate and from pending/missing evidence. If the exception's exact denominator semantics cannot be resolved from data, mark it unavailable/ambiguous rather than silently tightening the rule.

#### H5 — Confirmed zero outcomes and CPO-unavailable semantics are not explicit acceptance checks

**Evidence:** The source says when confirmed outcomes are zero, report spend and outcome count `0`, and make CPO unavailable rather than dividing by zero ([DECISION_RULES.md, cost_per_outcome](./DECISION_RULES.md#cost_per_outcome)). The architecture mentions zero denominators generally but does not state this exact three-part output behavior in its output validator checklist ([PHASE2_ARCHITECTURE.md, Validator checks](./PHASE2_ARCHITECTURE.md#validator-checks)).

**Impact:** An implementation can output `0` CPO, put `null` where a measured zero belongs, or drop the spend/outcome evidence.

**Required correction:** Add a contract-level validator and tests for confirmed spend > 0 / confirmed outcomes = 0: count is numeric `0`, CPO value is `null` with the appropriate unavailable status, and the delivery/outcome source IDs are cited. Keep pending outcome counts `null`, never zero.

#### H6 — Phase 1 null-settlement policy is described as optional instead of binding

**Evidence:** The architecture says null `settles_on` “may be considered settled” when reported by cutoff and calls the rule a policy to preserve/test ([PHASE2_ARCHITECTURE.md, Temporal and report status policy](./PHASE2_ARCHITECTURE.md#temporal-and-report-status-policy)). The completed Phase 1 decision rules state that if `settles_on` is null and `reported_on <= as_of`, the record may be considered settled/confirmed ([DECISION_RULES.md, Case and evidence boundaries](./DECISION_RULES.md#1-case-and-evidence-boundaries)). Conversely, an explicitly pending/null count still must not be made confirmed.

**Impact:** Different implementations may classify identical rows differently, changing eligibility and allocation.

**Required correction:** Make the audited rule an explicit policy: future settlement is not confirmed; null settlement may be treated as settled only for a non-null usable value reported by cutoff and only absent other evidence of pending/incomplete status. A null count/numerator remains pending when expected, otherwise unavailable; it never becomes zero. If campaign-specific evidence contradicts the default, flag it for review rather than overriding silently.

#### H7 — The cap-version lookup has no complete temporal precedence policy

**Evidence:** The architecture sorts by `(effective_on, reported_on, limit_id)` and requires both dates be at/before cutoff, but does not define which qualifying version wins when a later-reported row has an older effective date, when multiple distinct versions are simultaneously valid, or how same-effective-date conflicts are resolved ([PHASE2_ARCHITECTURE.md, Indexing and temporal policy](./PHASE2_ARCHITECTURE.md#indexing-retrieval-and-caching-strategy); [PHASE1_RELATIONSHIP_MAP.md, Time-versioned limit-key ambiguity](./PHASE1_RELATIONSHIP_MAP.md#time-versioned-limit-key-ambiguity)). It notes conflicts but not all overlapping-version cases.

**Impact:** Choosing the wrong row can authorize overspend or suppress valid capacity. Sorting by `limit_id` gives deterministic order, not business precedence.

**Required correction:** Define a selector using both `effective_on <= as_of` and `reported_on <= as_of`, then a documented precedence/overlap rule. Preserve all candidate `limit_id`s and selection/rejection reasons. If multiple non-equivalent rows remain valid and precedence is unspecified, fail closed for that candidate. Add tests for future effective, future reported, newer report/older effective, same-date conflicting values, and no eligible row.

### Medium

#### M1 — Evidence confidence is folded into “eligibility”

**Evidence:** The model defines `e_i=1` only if a usable metric exists and the secondary guardrail passes, in addition to scope/ad eligibility ([PHASE2_ARCHITECTURE.md, Decision variables and data](./PHASE2_ARCHITECTURE.md#decision-variables-and-data)). The source separately defines a scope's eligibility (`eligible=1`) and evidence/metric statuses ([DECISION_RULES.md, Eligibility and Evidence status](./DECISION_RULES.md#2-eligibility)).

**Impact:** Missing evidence could be described as “ineligible” rather than “eligibility unknown / not allocation-ready,” obscuring the true reason and misleading evaluations.

**Required correction:** Keep at least three independent states: scope/ad eligibility, metric/guardrail status, and allocation readiness. A candidate may be physically eligible but not safely allocatable because evidence is pending or unavailable. Emit the correct reason/status in provenance and rationale.

#### M2 — No explicit validation that all 14 multi-delivery arm groups were classified

**Evidence:** The architecture reports 14 such groups and gives a general pooling procedure ([PHASE2_ARCHITECTURE.md, Multi-delivery A/B arm aggregation](./PHASE2_ARCHITECTURE.md#multi-delivery-ab-arm-aggregation)). The relationship audit says each of those 14 has an arm with two deliveries, maximum two ([PHASE1_RELATIONSHIP_MAP.md](./PHASE1_RELATIONSHIP_MAP.md)).

**Impact:** Tests of a generic two-delivery fixture do not prove that the real 14 groups are pooled or rejected correctly, especially where definitions, scopes, snapshots, or status differ.

**Required correction:** Before enabling A/B conclusions, run a deterministic audit over every real multi-delivery arm. Record per-group delivery IDs, comparability decision, report status, pooling decision, and reason. Add a fixture for each distinct observed pattern; no group may silently disappear.

#### M3 — Snapshot/revision precedence and pooling are left as an unresolved design note

**Evidence:** `outcome_reports` and `secondary_reports` allow multiple dates per delivery/metric and have uniqueness only on `(delivery_id, event/metric, reported_on)` ([DATABASE_MAP.md](./DATABASE_MAP.md); [DATA_CATALOG.md](./DATA_CATALOG.md)). The architecture says “latest report wins” is not specified but does not define how metric computation behaves meanwhile ([PHASE2_ARCHITECTURE.md, Temporal and report status policy](./PHASE2_ARCHITECTURE.md#temporal-and-report-status-policy)).

**Impact:** Summing snapshots can double-count; choosing a later visible snapshot can be correct only if it supersedes earlier records.

**Required correction:** Until source semantics are resolved, do not aggregate multiple snapshots as additive observations. Keep report rows separate, or use a deterministic conservative ambiguity outcome. Include report IDs and values in diagnostics. Confirm an explicit supersession rule before enabling snapshot consolidation.

#### M4 — Net-value cost term and allocation unit are under-specified

**Evidence:** The architecture uses `c_i` in `(v_i*r_i - c_i)*x_i` but only says “cost interpretation” must be supported ([PHASE2_ARCHITECTURE.md, Objective selection](./PHASE2_ARCHITECTURE.md#objective-selection)). Requests contain `incentive_cost_usd`, which can be blank and whose interpretation is not a universally defined per-dollar coefficient ([DATA_DICTIONARY.md](./DATA_DICTIONARY.md); [DECISION_RULES.md, net_value](./DECISION_RULES.md#net_value)).

**Impact:** A per-order incentive could be subtracted as if it were per-dollar cost, yielding dimensionally invalid net value.

**Required correction:** Define units for each parsed term (per outcome, per dollar, fixed fee, or total cost) and express net value dimensionally. Apply only terms explicitly supplied by request/brief; otherwise do not compute that component.

#### M5 — Independent validator independence is not operationally defined

**Evidence:** The architecture calls for an “independent” validator and says it should recalculate metrics, but does not require separate implementation logic or a golden oracle ([PHASE2_ARCHITECTURE.md, Validator checks](./PHASE2_ARCHITECTURE.md#validator-checks)).

**Impact:** If writer and validator call the same faulty metric helper, the validator can reproduce rather than detect a calculation bug.

**Required correction:** Implement validator checks in a separate module with independently expressed arithmetic/constraint checks, or use an independent test oracle for critical formulas. It may share raw schemas/source loading, but should not trust writer-produced metrics or decision objects.

#### M6 — Complex rationale hallucination checks are described but not made testable

**Evidence:** The architecture proposes checking numeric strings and source IDs in LLM rationale prose ([PHASE2_ARCHITECTURE.md, LLM boundary](./PHASE2_ARCHITECTURE.md#llm-boundary)), but does not define claim extraction or how semantic support is established.

**Impact:** A rationale can make an unsupported qualitative causal or eligibility claim without containing an unknown number/ID.

**Required correction:** Prefer a deterministic rationale template generated from validated structured facts. If free-form prose is used, constrain it to a set of claim IDs and validate the referenced claims; do not rely on number/ID string scanning as semantic verification.

#### M7 — Scaling fallback is inaccurate for unindexed join columns

**Evidence:** The architecture suggests batched reads on existing primary keys if memory is constrained ([PHASE2_ARCHITECTURE.md, Indexing strategy](./PHASE2_ARCHITECTURE.md#indexing-retrieval-and-caching-strategy)). The schema has no index on `delivery_report.scope_id`, `ad_limits.scope_id/ad_id`, or `ab_tests.delivery_id`; the relationship audit inventories only primary/composite unique indexes ([DATA_CATALOG.md](./DATA_CATALOG.md#database-tables)).

**Impact:** Batching by a known primary ID can be efficient, but it does not make queries by unindexed join keys efficient; those may still scan full tables repeatedly.

**Required correction:** State that larger-than-memory operation needs a one-pass scan with streaming external/hash joins or a disposable sidecar/indexed copy. Use existing key indexes only where the queried prefix actually matches the index. Never add indexes to the source files.

#### M8 — Reproducibility controls omit model sampling/version controls

**Evidence:** The architecture keys caches by model/prompt/schema and records usage, but does not specify temperature, seed where supported, pinned model snapshot, or provider/API version ([PHASE2_ARCHITECTURE.md, Token, cost, cache, and privacy controls](./PHASE2_ARCHITECTURE.md#token-cost-cache-and-privacy-controls)).

**Impact:** Identical evidence may yield different interpretations or creative prose; model alias drift can invalidate cache/reproduction assumptions.

**Required correction:** Record exact provider/model snapshot, endpoint/API version, decoding parameters, prompt/schema versions, and input evidence hash. Keep model outputs non-authoritative; deterministic metrics and allocation must remain stable if the model response changes or is disabled.

#### M9 — Cap-version sorting is reported as linear when it is not

**Evidence:** The complexity table says cap versions take `O(L)` “to group/sort,” then `O(log k_i + v_i)` per lookup ([PHASE2_ARCHITECTURE.md, Big-O complexity](./PHASE2_ARCHITECTURE.md#big-o-complexity)). Grouping is expected linear with hashing, but comparison-sorting arbitrary versions requires `O(L log L)` overall (or an explicitly bounded per-key sort cost).

**Impact:** This does not affect the current small catalog materially, but the stated complexity is not accurate as written and obscures the actual cost of sorting versions.

**Required correction:** State `O(L log L)` for global sort, or `O(sum_p k_p log k_p)` for sorting versions within each pair. The per-candidate lookup bound may remain `O(log k_i + v_i)` after that preprocessing.

### Low

#### L1 — Transcript pipeline wording should match the repository's exact append-only log format

**Evidence:** `AGENTS.md` requires an entry for each user turn with `User Prompt`, `Agent Response Summary`, `Actions`, and `Context`, and requires unavailable metadata to be recorded without placeholders. The architecture says genuine records are appended, but does not restate these required labels ([PHASE2_ARCHITECTURE.md, Component responsibilities](./PHASE2_ARCHITECTURE.md#component-responsibilities)).

**Required correction:** Require the exact `AGENTS.md` format, append-only UTF-8/LF, redaction of secrets, and honest unavailable metadata. Do not treat model-call telemetry as a substitute for the conversation/agent trace export.

#### L2 — Money precision and zero-outcome policy remain implementation gates

**Evidence:** The architecture correctly notes currency precision is unspecified but also proposes `Decimal` and exact budget equality ([PHASE2_ARCHITECTURE.md, Output contract](./PHASE2_ARCHITECTURE.md#output-contract-and-independent-validation)). The source says CPO is unavailable with zero confirmed outcomes ([DECISION_RULES.md](./DECISION_RULES.md#cost_per_outcome)).

**Required correction:** Preserve source numeric precision; choose and document output rounding only after reviewing accepted output conventions. Keep unrounded internal values for validation and add explicit zero-outcome tests.

## Complexity assessment

The main design estimates are otherwise credible for the audited scale: one-time reads and hash-index construction are expected `O(T)`, request work is proportional to linked evidence/candidates, output work scales with serialized output/evidence size, and MILP worst-case exponential behavior is correctly acknowledged. Expected hash lookup bounds should not be presented as deterministic worst-case bounds. The stated unindexed fallbacks are appropriately worse, but any large-data fallback must avoid repeatedly scanning unindexed join columns (M7). Sorting report snapshots also has a sorting cost unless the input order is guaranteed; preserve the distinction between that preprocessing and per-delivery lookup.

## Required corrections before implementation

At minimum, revise the design or document owner-approved decisions for C1 and H1-H7. Before a spend allocation can be enabled:

1. Add grouped scope-cap constraints, separate pair-level ad caps, and tests for shared scope budgets.
2. Specify how historical metrics can support a rollout decision without presenting unobserved future outcomes as confirmed; label forecasts projected and define objective tie-breaks.
3. Keep status per metric and per arm; preserve a confirmed primary when only a secondary is pending.
4. Require the complete per-arm content specified by `output_json.md` in comparison findings and validate it.
5. Resolve null-count / null-settlement and zero-denominator exceptions against the audited rules; keep all unknown cases explicit.
6. Define temporal cap selection and fail-closed behavior for overlapping valid versions, preserving all candidate cap IDs.
7. Define units for net-value/incentive terms and distinguish physical eligibility from evidence readiness.
8. Independently audit all 14 multi-delivery groups and define snapshot precedence before pooling.
9. Make validator computations meaningfully independent of the output-generation calculations.
10. Specify exact model reproducibility parameters and use deterministic rationale templates or claim-linked prose.
11. Correct the scaling fallback for unindexed join columns, and ensure the log implementation follows `AGENTS.md`.

## Phase 3 acceptance criteria

Phase 3 implementation may be accepted only when all of the following hold:

- Input integrity: source files remain unchanged; 500 unique scored cases load; sample rows remain test fixtures only; all one-to-many joins preserve rows and IDs.
- Retrieval: every case links only to its own scopes and campaign; peer ads cannot become funded campaign variants; all actual source IDs are retained.
- Temporal rules: every delivery/report/experiment/segment/cap uses `as_of`; `effective_on` and `reported_on` are both enforced for caps; future settlement is never confirmed; null values never silently become zero.
- Metrics: exact event/metric names; correct denominators; CPO zero-outcome behavior; secondary numerator/denominator formulas; independent oracle tests for boundary, pending, unavailable, and zero cases.
- A/B: all 98 comparisons and all 14 multi-delivery arm groups are classified; each arm includes all valid delivery IDs; only compatible additive evidence is pooled; per-metric status remains separate; snapshot double-counting is prevented.
- Constraints: shared scope caps constrain the sum of all candidate spend in a scope; each applicable ad-pair cap constrains its pair; block variables and budget are enforced; ambiguous/missing capacity cannot create unsupported spend.
- Allocation: objective and any marginal response assumptions are documented; projections are labeled projected; no unsupported objective coefficient; deterministic tie-breaks; infeasibility or uncertainty leaves unsupported budget unallocated.
- Output: exact eight-column header/order, UTF-8/LF, exactly one output per scored case, each `_json` cell parses to an array of objects, `null`/`0`/`[]` semantics pass, all required comparison details are present, evidence IDs resolve to the right source type, and total allocations plus unallocated amount equal the request budget.
- Validator/evaluator: validator independently recomputes core metrics/constraints; invalid output is blocked rather than repaired; one evaluator verdict per scored case and usage reporting are generated from actual runs.
- LLM: cannot create or change metric values, evidence IDs, eligibility, caps, allocation amounts, comparison pooling, or evaluator hard verdicts; model-off run preserves deterministic outputs.
- Tests: focused tests cover each requirement above, including a regression for every observed multi-delivery A/B pattern and multiple temporal cap versions; test command and results are recorded truthfully.
- Audit artifacts: transcript turn is appended per `AGENTS.md`; genuine session traces and usage data are exported/verified rather than fabricated.

## Corrected Phase 3 implementation prompt

```text
Implement the next coding phase for the HackerRank Orchestrate December 2026 marketing campaign agent using the audited repository and the corrected Phase 2 architecture. Do not start by generating predictions.

Before coding:
1. Read AGENTS.md, docs/PHASE1_FINAL_AUDIT.md, docs/PHASE1_RELATIONSHIP_MAP.md, docs/PHASE2_ARCHITECTURE.md, docs/DECISION_RULES.md, docs/DATABASE_MAP.md, and dataset/output_json.md.
2. Resolve or explicitly gate every Critical and High finding in docs/PHASE2_REVIEW.md. Do not guess missing data semantics. If an issue cannot be resolved from the source contracts, ask for a decision or implement a fail-closed state and leave unsupported money unallocated.
3. Make no changes to original dataset files, SQLite databases, briefs, media, .env, or submission templates. Do not print or log secrets.
4. Keep source databases read-only. Do not add code that makes LLM output authoritative for numeric calculations, eligibility, caps, pooling, or allocation.

Implementation requirements:
- Build read-only indexed retrieval so all source tables are scanned at most once per run (or selected by verified indexed keys); retain exact source rows and provenance IDs.
- Join request -> case scopes -> deliveries -> ads; join delivery -> outcome, secondary, A/B, and video records; join limits by exact scope/ad and applicable effective/report dates. Validate campaign membership and prevent peer ads from becoming funded variants.
- Keep each metric's status separate: confirmed, pending, unavailable, partial_window, or projected. Enforce the audited as_of, settlement, null, and zero rules. Never convert pending or missing data to zero.
- Calculate only supported historical metrics deterministically. Treat any future response rate as projected and use it only if explicitly authorized by the request/evidence. Do not use a historical CPO as an unstated forecast.
- Enforce scope caps as aggregate constraints across every ad funded in that scope, plus exact applicable scope/ad cap constraints and request budget. Resolve cap versions with both effective_on and reported_on; fail closed on unresolved overlap/conflict. Never assume remaining_capacity is dollars without evidence.
- Group A/B records by comparison_id and arm_id, retaining every delivery_id. Audit all 14 observed multi-delivery arm groups. Pool spend/counts only when evidence proves observations are compatible and additive; never sum superseding snapshots. Compute ratio metrics from aggregated numerators/denominators, not averages of per-delivery rates. Keep primary and secondary statuses separate.
- Use deterministic ranking for separable cases and an LP/MILP only for documented coupled or discrete constraints. Specify objective units/tie-breaks; independently validate all outputs. If the objective is not supported or the problem is infeasible, leave unsupported budget unallocated.
- Use an LLM only for constrained request interpretation, selective creative suggestions based on actually inspected assets, and optional rationale prose. Require structured outputs and claim/source provenance. The model may not invent visual details, cite IDs it did not receive, write numeric metrics, or override hard checks. Provide a model-off mode and record actual provider/model/version/decoding parameters and usage without credentials.
- Implement strict typed nested output models from the published prose, while not inventing undocumented optional-field restrictions. Enforce the exact CSV header/order, all JSON array/object shapes, evidence-source validity and ownership, per-arm comparison details, eligibility, temporal cap application, currency arithmetic, and:
  sum(allocation_usd) + unallocated_budget_usd == request budget.
- Implement an independent validator that recalculates metrics and constraints from source evidence rather than trusting writer outputs. Write final artifacts atomically only after all hard checks pass.
- Follow AGENTS.md for append-only per-turn logging and real trace handling. Never reconstruct unavailable traces, model IDs, usage, or prompts.

Work in small verifiable stages. For each stage, add focused tests before proceeding. Tests must cover cutoff/settlement boundaries, null and measured-zero behavior, exact success-event denominators, secondary limits, scope caps shared across ads, temporal cap conflicts, all observed A/B arm delivery patterns, pending secondary with confirmed primary, incomplete-primary with confirmed secondary, budget conservation, evidence citations, malformed nested JSON, and read-only input integrity.

Do not run the full 500-case pipeline or generate root output.csv until the above gates and targeted tests pass and I explicitly authorize the full run. Do not commit or push.
```

## Files and review scope

This review deliverable is `docs/PHASE2_REVIEW.md`; the required review-turn entry is appended to root `log.txt`. The Phase 2 architecture, Phase 1 documents, code, tests, datasets, CSVs, SQLite files, `.env`, and submission artifacts were not modified. No test suite or 500-request pipeline was run.
