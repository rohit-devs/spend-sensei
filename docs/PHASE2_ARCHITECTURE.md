# Phase 2 — Architecture and Complexity

## Scope and design principles

This is a design document only. It specifies a deterministic, auditable pipeline for the 500 scored requests; it does not implement the pipeline or generate predictions. The completed Phase 1 audit and the published output guide are the source of truth.

The architecture is organized around these invariants:

1. Original CSVs, SQLite databases, briefs, and media are read-only.
2. Every metric and material claim has provenance to the exact source records and the cutoff policy used.
3. Hard constraints and arithmetic are deterministic Python/SQL, never delegated to an LLM.
4. Report state remains explicit: `confirmed`, `pending`, `unavailable`, `partial_window`, or `projected`. Missing or pending data never silently becomes zero or confirmed.
5. Unknown or conflicting evidence fails closed: do not allocate against unsupported eligibility, caps, metrics, or citations; report the ambiguity and leave money unallocated.
6. Output generation is deterministic serialization followed by an independent validator.

### Observed scale and variables

Use the following symbols in the complexity analysis:

| Symbol | Meaning | Current observed value |
|---|---|---:|
| `N` | Scored requests | 500 |
| `A` | Ads in `ads.sqlite` | 221 |
| `S` | Scopes in `case_scopes.sqlite` | 1,239 |
| `D` | Delivery rows | 2,155 |
| `R` | Outcome plus secondary report rows | 4,571 + 2,193 = 6,764 |
| `L` | Ad-limit rows | 792 |
| `C` | Candidate `(request, ad, scope)` placements evaluated | Data-dependent; upper bound `sum_i A_i*S_i`, where `A_i` and `S_i` are campaign ads and request scopes |
| `B` | Unique campaign briefs | 30 |
| `M` | Media assets | 88 |
| `E` | Evidence references emitted across outputs | Data-dependent |
| `J` | Total serialized output bytes / JSON nodes | Data-dependent |
| `V` | Media frames or images selectively inspected | Request-dependent; zero for cases not needing creative inspection |

`N`, `A`, `S`, `D`, `R`, `L`, and `C` are used consistently below. “Expected” complexity assumes Python hash maps have expected O(1) lookup; worst-case collision behavior for hash maps is O(n) per lookup. Sorting-based indexes instead provide deterministic O(log n) lookup after construction.

## Pipeline architecture

```text
CSV requests ──> Request validation ────────────────┐
Campaign briefs ──> Brief index ────────────────────┤
Read-only SQLite ──> one-time catalog/index build ──┤
Media inventory ──> selective asset inspection ────┤
                                                    v
   Case evidence retrieval -> cutoff/status normalization
          -> metrics and A/B aggregation
          -> eligibility / guardrails
          -> allocation and optional optimizer
          -> evidence-grounded explanation / structured DTO
          -> independent output validator
          -> atomically written CSV + evaluation artifacts

Per-run structured transcript/log metadata and trace accounting
  run alongside the pipeline; no secrets or synthetic entries.
```

### Component responsibilities

`Dependencies` lists libraries/services at the design boundary, not a claim that they already exist in Phase 1. Pure deterministic stages should remain usable with model access disabled.

| Component | Responsibility; inputs -> outputs | Dependencies / execution | Failure handling |
|---|---|---|---|
| Run configuration and input manifest | Resolve project-root-relative paths, identify expected input files, set model/cache/optimization policy, and record file hashes and run ID; paths/config -> immutable run manifest | Python stdlib `pathlib`, `hashlib`, dataclasses; deterministic | Missing or unreadable required inputs fail the run before output writing. Never read or log `.env` values; only report whether required configuration is present. |
| Request loader and validator | Load all 500 scored rows and optional sample rows; validate exact required fields, IDs, dates, numeric values and row widths; preserve original strings alongside typed values; CSV -> typed request records and ID index | Python stdlib `csv`, `decimal`, `datetime`; Pydantic strict models; deterministic | Reject malformed rows, duplicate/missing IDs, invalid dates/numbers, and mismatched headers. Do not coerce invalid or blank values to invented defaults. |
| Campaign brief retrieval | Parse the explicit Campaign ID from supported brief text and retrieve exactly one matching brief; request campaign ID + brief index -> brief text/sections and source locator | Deterministic parser/regex or explicit text sections; no LLM required for lookup | Missing, multiple-ID, or duplicate brief mappings are surfaced. Request interpretation may be sent to a model only with the retrieved brief and an ambiguity flag; no guessed brief is substituted. |
| SQLite access and catalog | Open discovered SQLite files read-only; inspect schema and create row/key metadata; return records via bound values and safely quoted identifiers; source DBs -> typed rows/catalog indexes | Python `sqlite3`; read-only URI mode; deterministic SQL/Python | Missing DB/table/column, malformed values, or read errors are explicit failures. Do not alter source DBs or build writable indexes in them. |
| In-memory retrieval indexes | Build case->scopes, campaign->ads, scope->deliveries, ad->deliveries, delivery->outcome/secondary/A-B/video rows, `(scope, ad)`->limit versions, and source-ID->record registries; base tables -> indexed maps | Python dictionaries, `defaultdict(list)`, and sorted version arrays; deterministic construction | Detect duplicate keys where uniqueness is required. Keep one-to-many lists; do not overwrite records sharing a non-unique logical key. |
| Evidence collection and provenance | Collect only records connected to a request's case/campaign/placement, maintain source IDs, query path and candidate exclusions; request + indexes -> `EvidenceBundle` with typed records and provenance edges | Deterministic Python joins; optional SQL selection; no LLM | Orphan/mismatched case, ad, campaign, or scope joins are quarantined and reported. Evidence is not silently discarded if it changes a decision. |
| Temporal/status normalization | Apply `as_of` to delivery, report, experiment, segment, and cap evidence; assign statuses independently per metric; raw evidence bundle -> cutoff-valid evidence with exclusion reasons/status | Deterministic date comparisons and rules from `DECISION_RULES.md` | Exclude future `reported_on` and `delivery_date`; future `settles_on` is pending. Apply the audited null-settlement allowance only to non-null usable values absent contrary evidence. A null count/numerator is never zero. |
| Metric calculation and aggregation | Match exact success event/secondary metric; compute historical CPO, net value, confirmed counts/rates, and request-authorized projections; normalized evidence -> per-metric records with formulas, statuses, and source IDs | Python `Decimal` for money, integer/Decimal arithmetic for rates; deterministic | Status each metric independently. Null/zero-denominator and pending rules above apply. Unsupported pooling, mismatched definitions, or incomplete windows cannot produce confirmed aggregates. |
| A/B analysis | Group comparison rows by comparison and arm, then all delivery IDs in each arm; compare only cutoff-visible designs and compatible evidence; A/B rows + normalized metrics -> per-arm/per-metric result plus comparison completeness state | Deterministic Python aggregation/rules; optional LLM only to paraphrase validated facts | Audit all 14 multi-delivery groups. Pool only compatible additive evidence. Keep primary and secondary statuses separate; incomplete/incomparable metrics cannot establish a winner. |
| Eligibility and guardrails | Decide campaign-ad membership, request scope ownership, `eligible=1`, full dimensions, confirmed secondary pass, cap selection, and evidence sufficiency; candidate + evidence -> separate physical eligibility, per-metric guardrail status, allocation-readiness, reasons, and applicable bounds | Deterministic rules; exact IDs and comparisons; no LLM | Unknown physical eligibility remains unknown; pending guardrail or unsupported capacity prevents allocation readiness. A lack of evidence is not reported as physical ineligibility. |
| Creative asset catalog and inspector | Resolve catalog media paths and inspect only assets needed to answer the request; media metadata + selected paths/timestamps -> asset facts, optional frame/image observations, locators | Deterministic path/format validation and `ffprobe`/frame extraction; vision model only where approved/configured | Missing/corrupt asset, invalid timestamp, or failed frame extraction produces an explicit unavailable observation. Never state visual content without a successful inspection; cite asset path and source record. |
| Allocation engine / optimizer | Choose spend across allocation-ready candidates subject to the request-authorized objective, global budget, shared scope caps, exact pair caps, blocks, and guardrails; candidates + metrics -> allocations and unallocated remainder | Deterministic ranking for separable cases; LP/MILP solver (e.g. SciPy) only for coupled constraints; deterministic post-check | Historical metrics alone do not authorize a future response coefficient. If projection/objective inputs or capacity are unsupported, allocate zero and retain budget. Solver failure/infeasibility is surfaced; never fall back to unconstrained allocation. |
| Request interpretation and ambiguity triage | Extract intent from natural-language request/brief into a constrained, typed interpretation: objective terms, candidate filters, requested test, explicit formulas/blocks, uncertainty flags; request + brief + available schema -> interpretation object and citations | LLM with strict schema and bounded context, then deterministic schema/allow-list validation | Low confidence, conflicting instructions, unsupported numbers, or invalid schema causes deterministic fallback only where unambiguous; otherwise escalate to safe unallocated plan with an ambiguity record. |
| Explanation and structured DTO | Explain a previously fixed decision using metric/provenance DTOs; format exact output-object structures | LLM optional for rationale/creative prose; deterministic Pydantic construction and JSON/CSV serialization | LLM cannot write numeric fields or IDs. Reject unknown source IDs, invalid output shape, or prose claims not linked to provenance. Retry only bounded schema-format failures; then fail the case/run rather than fabricate. |
| Independent output validator | Validate complete output against exact CSV columns, input ID coverage, documented nested JSON requirements, evidence registry, temporal status, independent metric arithmetic, eligibility, shared/pair caps, and budget conservation | Separate deterministic module with independently expressed arithmetic/constraint checks; it may share raw schemas and source-ID registry but not writer metric/decision helpers | Any invalid row blocks publication; diagnostics identify case/field/rule. Write to a temporary output then atomically replace final output only after all checks pass. |
| Evaluator | Review each scored case from evidence retrieval through metrics, constraints, comparisons, creative claims, and decision; output per-case verdict and aggregate checks | Deterministic checks first; optional LLM rubric for qualitative explanation with evidence payload; no LLM override of hard checks | Missing evidence, failed hard constraints, unsupported claims, or invalid JSON is a fail. Evaluator stores verdicts and its run provenance; it does not repair output. |
| Transcript, trace, and usage accounting | Append one genuine entry per user turn using the exact `User Prompt`, `Agent Response Summary`, `Actions`, and `Context` labels in `AGENTS.md`; separately record provider-reported calls/tokens/cost and trace-export completeness | Harness/session export plus append-only UTF-8/LF log; redaction review | Never synthesize missing tool traces or model usage. Record unavailable metadata in a note and omit unavailable placeholders/fields; keep secrets out and mark trace archive pending until real export is verified. |

## Data flow and evidence contract

### One-time load and indexed retrieval

1. Resolve the project root and hash input files without modifying them.
2. Parse scored requests, build `request_by_case_id`; parse samples separately as test fixtures, never as scored inputs.
3. Parse briefs by their explicit unique Campaign ID. Build `brief_by_campaign_id`.
4. Open all SQLite files read-only and retrieve tables once for this dataset scale, or issue bounded parameterized queries if memory is constrained. Build indexes in memory. Do not assume the source DBs have foreign keys or indexes on join columns.
5. Build media metadata/reference indexes from the `ads.media_path` catalog without opening every asset.
6. For each request, retrieve only its scopes and campaign ads; attach relevant deliveries, reports, caps, comparisons, segment metrics and ad records through indices.
7. Record every source row used and every exclusion reason. Then apply the cutoff, normalize status, calculate metrics, decide eligibility, and allocate.

Each derived evidence item should contain at least: `case_id`, entity key(s), source table, source primary ID(s), raw value(s), normalized value, formula/aggregation method, `as_of`, `reported_on`, `settles_on` where present, status, inclusion/exclusion reason, and links to the records from which it was derived. Provenance is data, not generated prose.

### Temporal and report status policy

- Apply `delivery_date <= as_of`, `reported_on <= as_of`, and (for limits) `effective_on <= as_of` independently. Preserve excluded row IDs and exclusion reasons; never discard provenance because a row is outside the cutoff.
- Status is assigned to each individual metric, not to an entire delivery, candidate, or comparison:
  - `confirmed`: the non-null measured value is available by cutoff and settled. A future `settles_on` is not confirmed. Following the audited rule, a null settlement date may count as settled only when `reported_on <= as_of`, the measured value is non-null, and there is no evidence that the result/window is still pending.
  - `pending`: the source/request establishes that a non-null result is expected but it is not settled by cutoff, or explicitly marks a null count/numerator as pending. The value remains JSON `null`.
  - `unavailable`: no usable value can be established and there is no evidence that a result is expected (including missing records and undefined rates). Keep a separate internal reason, such as missing, zero denominator, or ambiguous snapshot.
  - `partial_window`: use only when evidence explicitly establishes incomplete window coverage; do not infer it from a short reporting delay.
  - `projected`: use only for a request-authorized projection formula. Never use a projected number as confirmed evidence or as a confirmed eligibility pass.
- Null is not zero. A confirmed non-null count of `0` is measured zero. A null count/numerator known to be pending remains pending; otherwise it is unavailable. For CPO, preserve the confirmed spend and outcome count `0`, but set CPO to `null` with status `unavailable`; never divide by zero. A pending outcome count remains `null`, not `0`.
- For secondary rates, calculate `100 * numerator / denominator` only when denominator is positive and numerator is non-null and usable. A settled numerator of `0` with a positive denominator is a measured `0%`. For denominator `0`, retain a settled numerator of `0` as a confirmed zero count if the source supports it, but the percentage is undefined: output rate `null`, status `unavailable`, and `meets_limit=null`. If denominator is zero with any other numerator, or the numerator is missing, the rate is unavailable unless pending is explicitly established. This follows the source's zero-denominator exception without fabricating a defined rate; the exact intended interpretation of “confirmed zero” remains an explicit source ambiguity.
- `partial_window` and `projected` must be supported by explicit request/evidence inputs. Keep their values/statuses distinct from confirmed measurements.
- Multiple report rows for one delivery/event or delivery/metric are not presumed additive and are not presumed superseding snapshots. If more than one cutoff-visible row competes for the same metric and no source rule establishes revision precedence, retain every report ID, mark the derived metric internally `incomplete/ambiguous`, and expose no aggregate value (`null`, status `unavailable`, unless a pending state is explicitly known). Do not select “latest wins” or sum the rows by guess.

### Multi-delivery A/B arm aggregation

There are 98 A/B comparisons with two distinct arms each; 14 arm groups contain two delivery records. Treat `comparison_id` + `arm_id` as an arm grouping key, not a unique record key. `delivery_id` distinguishes records.

For each arm, maintain (a) an internal comparison state (`complete`, `incomplete`, or `incomparable`) and (b) a separate metric record/status for every primary and secondary metric on every delivery. “Incomplete” is not a new output metric status; output status values remain those in the published guide.

1. Enumerate all delivery IDs for `(comparison_id, arm_id)`, then join each to scope/ad and relevant reports. Retain every contributing and excluded ID.
2. Audit all 14 observed multi-delivery arm groups before enabling pooling. Check assignment, intended cohort, placement/scope, offer, date/window, exact success event/metric, report status, and whether observations are disjoint additive records or revisions. The `held_fixed` text is not proof of row-level comparability.
3. Pool primary metrics only when the primary evidence across required deliveries is confirmed, compatible, disjoint/additive, and free of unresolved snapshot ambiguity. Sum spend and qualifying counts, then calculate pooled CPO as `sum(spend) / sum(confirmed qualifying outcomes)`, never as an average of per-delivery CPOs.
4. Pool each secondary metric independently, and only when its numerator/denominator observations are confirmed, compatible, and additive. Calculate `100 * sum(numerator) / sum(denominator)`, not an average of percentages. Apply the zero-denominator policy above.
5. A pending secondary value does not downgrade a confirmed primary result; a pending primary does not downgrade a confirmed secondary result. The affected metric alone is `pending` (or `unavailable` where no expected result is established). If a required delivery is pending, a full-arm pooled metric is pending; preserve any confirmed subtotal internally with its contributing IDs but do not present it as the full-arm confirmed value.
6. If rows overlap, snapshots/revisions, or differ in definitions/windows, mark the arm metric incomplete/incomparable, retain all evidence IDs and do not claim a pooled value or winner. Never sum snapshots. Missing comparability semantics remain a reason to block pooling, not a reason to drop records.
7. Attribute causal credit only to an isolated changed element. Otherwise describe the whole variants as different; do not infer causality from a raw performance difference.

## Allocation model

### Separate historical measurements from the rollout model

Historical metrics are facts about observed delivery only:

```text
historical_CPO_i = confirmed_historical_spend_i
                   / confirmed_historical_qualifying_outcomes_i
```

If the confirmed outcome count is zero, keep the count as numeric `0` and CPO as unavailable (`null`). Historical CPO, conversion rate, and A/B results may be reported and used as historical evidence, but are not automatically a marginal response curve for new spend.

A future-response function `Qhat_i(x)` (expected qualifying outcomes at rollout spend `x`) exists only when the request explicitly supplies or authorizes a projection formula and the necessary evidence supports its inputs. For the specific authorized linear historical-ratio formula, `Qhat_i(x) = floor(x * historical_outcomes_i / historical_spend_i)` where the request requires integer projection; preserve the unrounded intermediate and label the result `projected`. Do not extrapolate beyond a cap, combine incompatible cohorts, or infer diminishing returns/confidence bounds. Other formulas must come from the request/evidence, not be invented.

If no request-authorized future-response formula or direct deterministic allocation rule exists, the system may report historical measurements and eligibility but cannot claim to optimize future outcomes. It must leave the unsupported rollout budget unallocated. `max_confirmed_outcomes` cannot make not-yet-observed future results confirmed; an authorized forward-looking allocation is optimized against projected outcomes and labeled accordingly.

### Eligibility states and candidate set

For request `k`, scope `s`, and campaign ad `a`, define candidate `i=(k,s,a)` and rollout allocation `x_i >= 0` USD. Track three independent deterministic states:

1. `scope_ad_eligibility`: eligible / ineligible / unknown from case ownership, campaign membership, full audience/market/channel/device/OS/language/age compatibility, and the source `eligible` field.
2. `metric_guardrail_state`: confirmed pass / confirmed fail / pending / unavailable / incomplete, independently for each metric.
3. `allocation_readiness`: ready only when hard eligibility is established, the required secondary guardrail has a confirmed pass, the objective has supported inputs, applicable capacity is known, and provenance is complete.

Missing evidence is not a physical ineligibility finding. It prevents allocation readiness and must retain its reason. Peer ads remain benchmarks, never funded candidates. No LLM can set or override any of these states.

### Budget and shared-cap constraints

Let `B_k` be the request's rollout budget and `u_k >= 0` its unallocated remainder. For each allocation-ready candidate, enforce:

```text
sum(i in candidates for request k) x_i + u_k = B_k
x_i >= 0
x_i = 0 for any candidate not allocation-ready
```

For each request scope `s` with a known, applicable USD scope/placement cap `S_ks`, enforce the **shared** cap across all selected ads in that scope:

```text
sum(a in campaign ads eligible for scope s) x_(k,s,a) <= S_ks
```

This is not a per-ad bound. For each exact `(scope_id, ad_id)` pair with a known applicable USD cap `P_ksa`, enforce:

```text
x_(k,s,a) <= P_ksa
```

The request budget is a third, independent aggregate bound. The scope cap is a placement cap as documented in the decision rules; apply it to the sum of new allocations in that placement. If a source cap is explicitly cumulative rather than incremental, subtract only prior spend in the explicitly defined matching accounting period, using cited delivery rows. If the total-vs-incremental basis cannot be established, the affected cap cannot authorize spend. Do not take a minimum of caps with incompatible units/bases or subtract historical spend based on an assumed window.

An allocation must be supported by at least one explicit applicable USD capacity (scope cap and/or exact pair cap) and obey every known compatible bound. A missing scope cap or ad cap is not interpreted as unlimited; the other independently valid cap may still bound spend. If no USD capacity supports the allocation, withhold that amount. `remaining_capacity` is an INTEGER with undocumented units and is never treated as USD absent an explicit source definition.

For an `ad_limits` pair, first require both `effective_on <= as_of` and `reported_on <= as_of`. Exclude future-effective or future-reported rows, preserving their IDs and exclusion reasons. Find the greatest eligible `effective_on`; older effective versions are historical unless a later `reported_on` than the selected effective version signals a possible retrospective correction, in which case fail closed pending source clarification. At the greatest effective date, compare all eligible reports for semantic equivalence (cap value, currency, and total/incremental basis). If they differ, do not assume the latest report supersedes the earlier one: the pair is ambiguous and cannot authorize spend. If equivalent, the greatest `reported_on` may be the representative row, but retain all equivalent `limit_id`s as provenance. At a tie on both dates, any non-equivalent values are likewise ambiguous. Record the full candidate set, selected ID(s), and reason. If none qualify, the pair cap is unavailable, not unlimited.

This precedence is an explicit fail-closed policy, not a fact declared by SQLite. Source meaning of cap revisions, whether some limits are cumulative, and the unit of `remaining_capacity` remain unresolved; ambiguous cases cannot be funded until authoritative semantics are supplied.

If request `k` requires complete blocks of amount `q_i`, use integer `n_i >= 0` with `x_i=q_i*n_i` and enforce all budget and shared/per-pair cap constraints over those values. Never partial-fund a block where the request prohibits it.

Allocations are continuous nonnegative USD variables unless the request explicitly requires whole blocks or another discrete unit. Do not invent a cents/minimum-spend granularity. Introduce a binary `y_i` only when an evidenced launch/activation rule or fixed fee requires it. Let `m_i` be a source-defined minimum launch allocation, if one exists, and `U_i` the tightest applicable, compatible upper bound from request budget and verified caps:

```text
m_i * y_i <= x_i <= U_i * y_i
y_i in {0,1}
```

Use the lower link only when the source defines that minimum; if the fee trigger is “any positive spend” but no minimum allocation or exact activation rule is available, a finite MILP cannot encode that strict condition without inventing an epsilon. Do not optimize that plan. A fixed fee `F_i` enters an objective only if the request defines the fee, its trigger, and whether it belongs in that objective's cost basis. In particular, do not add a test fee to rollout spend or infer that a net-value fee term belongs in CPO.

### Objective and tie-break policy

The objective applies to the new allocation, not to retrospective historical metrics. An optimizer receives coefficients only from an explicit request-authorized projection or direct objective rule:

- **`max_confirmed_outcomes`:** maximize `sum_i Qhat_i(x_i)` only when the request supplies/authorizes the projection formula. The resulting future outcomes are `projected`, not confirmed. Without such a formula, report historical confirmed counts and do not optimize new spend against them.
- **`net_value`:** compute only from the request-defined signed per-qualifying-unit value and explicit costs, with units preserved. For an authorized projection, a linear example is `sum_i (v_i - g_i) * rho_i * x_i - sum_i x_i - sum_i F_i*y_i`, where `v_i` is USD contribution per qualifying unit, `g_i` is an explicitly defined USD incentive per unit, `rho_i` is projected qualifying units per USD, `F_i` is an explicitly defined fixed fee in USD, and `y_i` is the binary activation variable linked to allocation by the constraints above. Omit a term unless the request defines its units and confirms it is not already included in another signed contribution. Nonlinear or differently-unitized request formulas must be implemented as stated or treated as unsupported; no generic `c_i` is inferred.
- **`cost_per_outcome`:** historical CPO is a reported metric, not an allocation coefficient. Define `Q(x)=sum_i Qhat_i(x_i)` only from an authorized projection and define `C(x,y)` as rollout spend `sum_i x_i`, plus a fixed fee only if the request explicitly includes that fee in the CPO numerator. Minimize the fractional objective `C(x,y)/Q(x)` over feasible plans for which `Q(x)>0`; the ratio is undefined when projected outcomes are zero, null, or unavailable. For equal minimum-ratio solutions, maximize projected qualifying outcomes as the documented deterministic tie-break. A fee does not imply activation: its binary must be linked to the source-defined trigger and allocation. If no positive-outcome feasible plan or no authorized response model exists, do not assign a finite CPO or infer a zero ratio; withhold unsupported budget.

An allocation may not make any metric `confirmed` by virtue of the optimizer. `projected` values are kept separate from historical confirmed values. Evidence-confidence requirements are hard gates: exact event/metric, compatible period/cohort, resolved report state, valid provenance, and a confirmed secondary pass wherever required. No fabricated confidence interval or significance claim is permitted.

### When to optimize and when to withhold

- Use deterministic ranking/cap filling when the request supplies a clear ordering and supported comparable marginal coefficients, candidates are separable, spend is divisible, and all shared constraints are checked. Deterministic tie-break order: request objective; then greater supported projected qualifying outcome/net value as applicable; then stable `(scope_id, ad_id)` order. Do not use “cheapest historical CPO” as an implicit default.
- A linear objective with linear constraints and continuous allocations is an LP. A fractional CPO objective is **not** a linear objective and must not be sent to a plain LP as though minimizing its numerator minimized the ratio. If both numerator and projected-outcome denominator are affine and the feasible set is continuous, bounded, and restricted by source-supported rules to positive denominators with an attained optimum, an exact linear-fractional transformation (such as Charnes-Cooper) is valid. Otherwise use a solver/formulation that globally solves the actual ratio; do not substitute a historical ranking or an arbitrary linear surrogate.
- If source rules require binary activation, fixed fees, blocks, or other integer decisions, the ratio problem is mixed-integer fractional. A defensible method is a globally solved fractional-MIP procedure (for example, Dinkelbach iterations whose MILP subproblems are globally solved, with positive denominator guaranteed and convergence/residual checked), or exhaustive evaluation of the finite source-authorized discrete plans. If projections contain `floor` or other step functions, represent those steps exactly with source-supported discrete units/constraints and solve the resulting discrete fractional objective. Never use an arbitrary epsilon, guessed allocation unit, local-only nonlinear result, or unverified floating-point optimum. If the selected solver cannot represent or certify the required model, fail closed.
- A fixed-fee net-value objective is a MILP only when its coefficients and activation trigger are sourced, the activation binary is correctly linked to allocation, and all other terms/constraints are linear. If a positive-spend fee trigger has no source-defined minimum or exact discrete activation rule, do not approximate it.
- If the optimization has no supported coefficient, no feasible positive-outcome plan for CPO, only infeasible/ambiguous solutions, or no permitted amount rule, withhold unsupported budget. The base plan with optional placements is `x_i=0, u_k=B_k`; if source-mandated minimums or other hard requirements make even that plan infeasible, report a blocking infeasibility and do not publish a success-shaped allocation row. Leave budget unallocated when all candidates are ineligible/not allocation-ready, evidence is pending or incomplete, caps cannot support a USD upper bound, blocks do not fit, or the solver fails. Never replace a failed/ambiguous optimization with an unconstrained or LLM-generated allocation.

Every result is independently rechecked against eligibility, metric status, report provenance, temporal cap selection, aggregate scope caps, exact pair caps, blocks, and request-budget conservation.

## Output contract and independent validation

### Exact columns and JSON cells

The output header must be exactly and in this order:

```text
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

Each of the five `_json` cells is a JSON array containing objects. Use `[]` for no entries. Use JSON `null` for a missing, pending, or undefined value; use numeric `0` only for a measured zero. CSV cells contain compact, single-line JSON.

| Field | Contract explicitly stated by `dataset/output_json.md` | Conditional/optional guidance and limits |
|---|---|---|
| `allocations_json` | For each funded placement: ad variant ID, scope object with scope ID, amount in USD. | Empty is `[]`. No explicit nested JSON Schema, money precision, or required object-key validation rules are published beyond the prose/example. |
| `decision_metrics_json` | For each decision-relevant ad/placement: ad variant ID and scope; `primary` and `secondary`, each with `name`, `value`, `unit`, `status`; secondary also has `operator`, `limit`, `meets_limit` (`true`/`false`/`null`). Status vocabulary is `confirmed`, `pending`, `unavailable`, `partial_window`, `projected`. | Include candidates that affect the decision. Whether both metric objects are mandatory for every candidate with missing evidence is not formalized; represent unknown values/status without inventing values. |
| `creative_recommendations_json` | Identify ad variant (nullable for an idea without a base), `element`, and `proposed_change`. | `reference` is included when timestamp, image detail, or copy matters; cite source in evidence refs. The example is not a full closed schema. |
| `comparisons_json` | `arms`, `varied`, and `held_fixed` are lists of strings. Completed test: `status="analyzed"`, real comparison ID, finding. Proposed test: `status="proposed"`, null comparison ID, arm names, `decision_rule`. | For every analyzed comparison, the finding must report primary **and** secondary results for each arm; which arms pass the secondary limit; which metrics/results are pending or unavailable; and, for CPO, the spend and qualifying outcomes or, for a rate, its numerator and denominator when needed to verify it. Identify every delivery in a multi-delivery arm and give combined results only when pooling is supported. If prices are supplied, include estimated two-arm/fee cost, available-for-test budget, and `fits_budget`; include `fits_deadline` only when a test-result deadline is supplied. |
| `evidence_refs_json` | Each reference has `source_id` for a source record and `detail` for the supported claim. | The set of allowed source ID namespaces and whether brief paths can stand in for absent brief IDs need a precise validator policy; never emit made-up IDs. |
| `rationale` | Brief plain-text explanation of objective, budget, and secondary-limit fit. | No exact length or required sentence format is specified. |

`unallocated_budget_usd` is a numeric CSV scalar, not a JSON cell. The explicit conservation requirement is:

```text
sum(allocation_usd) + unallocated_budget_usd == request.budget_usd
```

Use the financial normalization policy below for all monetary comparisons and reconciliation. The output contract does not establish a currency quantum or rounding mode: do not assume cents or round. A zero allocation is allowed; if all budget is withheld, `unallocated_budget_usd == budget_usd`. One output row must exist for every scored input `case_id`, with no duplicates, omissions, or sample-only rows.

### Financial normalization and precision (M10)

Preserve each source value, SQLite declared/storage type, and normalized value separately. The normalization policy is versioned and deterministic:

- **CSV decimal text:** retain the raw field text and parse it directly with `Decimal`; do not route monetary columns through pandas/NumPy binary floats. Empty text is missing, not zero. Reject malformed or non-finite numeric text.
- **SQLite `REAL`:** Python's `sqlite3` interface normally supplies a binary `float`. Accept only a finite `float` or an integer (excluding `bool`); normalize a float with `Decimal(str(value))` using the runtime's shortest round-tripping decimal representation, and normalize an integer exactly with `Decimal(value)`. This is a declared canonicalization rule for reproducibility; it does **not** recover the original decimal text or precision lost when SQLite stored/read the `REAL`. Record the Python/runtime version, original Python type/value representation, and normalized decimal string for provenance. Do not claim that the normalized value is the source's intended decimal spelling.
- After normalization, do not mix `float` and `Decimal`. Use `Decimal` for monetary addition/subtraction, multiplication by monetary/authorized rates, allocation totals, fixed-fee totals, cap/budget comparisons, and conservation. Use an explicit local decimal context sized to the operands and number of terms; trap `Inexact`/`Rounded` during monetary operations instead of silently accepting context rounding.
- Do not quantize inputs or intermediate money, and do not assume a two-decimal/cents unit. Finite exact decimal operations remain exact. For a ratio such as CPO, retain exact Decimal numerator and denominator; if division terminates, the exact Decimal quotient may be used. If it does not terminate, do not silently round or serialize an approximation: output precision/rounding is absent from the source contract, so block publication of any required result that cannot be represented under an authoritative precision rule.
- JSON/CSV numeric serialization must not pass through `float`; parse financial JSON numbers with `Decimal`, reject NaN/infinity, and emit only finite decimal numeric tokens. No implicit exponent/scale conversion or rounding may change the normalized amount.

Missing/invalid semantics are explicit: missing request budget is invalid input; a missing/null cap is unknown and never unlimited; a measured zero budget, allocation, fee, or cap is numeric zero; negative or non-finite budget/cap/allocation values are invalid rather than coerced. A zero confirmed outcome count remains numeric `0`, while CPO is undefined/null/unavailable; pending, incomplete, and unavailable outcomes are never treated as zero. Invalid/non-finite SQLite values are unusable evidence and block any allocation depending on them.

If an optimizer uses a binary-floating-point solver, its result is only a candidate, not an accepted money value or proof of optimality. Convert each proposed numeric result under the same explicit normalization rule, then independently recheck all constraints and conservation in `Decimal`; reject rather than tolerance-adjust or repair a candidate that fails. If the solver cannot certify the required model/optimality without a tolerance that changes feasibility or ranking, fail closed.

The independent validator must load original CSV budget text and raw SQLite values independently, apply this same versioned conversion policy, parse emitted monetary values as `Decimal`, and recompute `sum(allocation_usd) + unallocated_budget_usd` exactly against the normalized request budget. It must also recompute each scope/ad bound and fixed-fee amount from source records, without writer helpers or binary-float arithmetic. Exact reconciliation is guaranteed only against these canonical normalized inputs—not against unrecoverable SQLite `REAL` lexical precision. If source representation uncertainty is material to a cap boundary, do not claim the intended cap is known; block that allocation pending authoritative source semantics.

### Validator checks

The comparison implementation maintains an internal typed finding per arm with `arm_id`, constituent `delivery_ids`, primary `{name,value,unit,status,spend,outcome_count}`, secondary `{name,value,unit,status,numerator,denominator,operator,limit,meets_limit}`, and an internal comparison state `complete`, `incomplete`, or `incomparable`. These internal fields are not added as undocumented output keys. A deterministic renderer writes the required facts into the published `finding` string; the validator verifies it against a canonical rendering of the independently recomputed arm records. Pending/unavailable fields render as such, never as zero. For an incomplete or incomparable comparison, the finding must say no winner is established; do not emit a new undocumented `status` enum. If the guide cannot express the incomplete state without misleading output, omit the comparison finding and document the limitation rather than inventing a contract.

The validator's minimum documented nested-shape checks are:

- `allocations_json`: each object has string `ad_variant_id`, object `scope` with string `scope_id`, and finite nonnegative numeric `allocation_usd`; the referenced ad/scope pair must exist and belong to this request.
- `decision_metrics_json`: each object has string `ad_variant_id`, `scope.scope_id`, `primary`, and `secondary`; both metric objects have string `name`, `unit`, and allowed `status`, plus finite numeric or null `value`. The secondary also has a documented comparison `operator`, numeric `limit`, and boolean-or-null `meets_limit`. A non-confirmed or undefined measurement cannot claim a pass/fail; CPO with confirmed zero outcomes has null/unavailable value.
- `creative_recommendations_json`: `ad_variant_id` is an actual ad ID or JSON `null`; `element` and `proposed_change` are strings. An optional `reference` must resolve to an actual copy/media locator and a video timestamp, when used, must be valid and in range. A visual claim requires actual inspection.
- `comparisons_json`: validate conditional analyzed/proposed fields as specified in the table and the canonical-finding contract above; never accept unknown comparison/arm/delivery IDs as supported evidence.
- `evidence_refs_json`: every object has string `source_id` and `detail`; resolve the ID including its source type and verify that the source supports the detail.
- `rationale`: plain text only; generated from validated facts or validated claim IDs.

All numeric cells and JSON numbers must be finite; booleans are not accepted as numeric amounts/counts. Reject negative allocations/unallocated budget and malformed types. Enforce `null` versus measured `0` according to the metric-state rules. These are minimum checks for documented fields, not a closed schema: optional keys and extra fields remain permitted where the guide is silent.

The independent validator should:

1. Check exact header and order, UTF-8, LF, one parsed CSV record per unique scored request, and exact case-ID set equality.
2. Parse each JSON cell with strict parsing, reject `NaN`/infinity/non-array/non-object shapes, and validate the documented required fields/types/status enumerations. In every `_json` cell, `null` means unavailable/pending/undefined, `0` means measured zero, and `[]` means no entries. Do not ban additional keys or optional shapes where the guide is silent.
3. Check all non-null source IDs against a registry built from actual request/brief/SQLite/media source records. Validate the referenced record type, not just string existence. Ensure each material metric has the delivery IDs and report IDs used to derive it.
4. Recalculate metrics from the provenance records, with the same explicit cutoff/window/settlement rules. Compare exact terminating numeric values exactly; compare rounded values only if an authoritative output precision/rounding rule exists. Otherwise block publication of a required inexact value rather than inventing a tolerance.
5. Revalidate request case ownership, campaign/ad membership, `ad_source`, full scope dimensions, `eligible=1`, confirmed secondary guardrail, temporal cap selection, and all monetary caps.
6. Check no allocation is made to an unknown/ineligible/pending-guardrail candidate; check allocation amounts are nonnegative, currency-valid, and within caps.
7. Check budget conservation and any request-defined blocks, test costs, or optimizer constraints.
8. For each `analyzed` comparison, check the comparison and both arm IDs exist by cutoff; check `arms`, `varied`, and `held_fixed` are string arrays; independently recompute primary and secondary metrics per arm; verify the deterministic finding contains both results, pass/fail/pending states, relevant spend and qualifying counts or rate numerator/denominator, and every constituent delivery ID for a pooled arm. A pending secondary never changes a confirmed primary status. Reject any winner claim when comparison state is incomplete/incomparable. For a `proposed` test, require null comparison ID and valid arm names/decision rule; validate cost/deadline fields only when the request supplies their inputs.
9. Check creative source path exists; any video timestamp is nonnegative, has start < end, and is inside the original duration when duration is verified. Do not require visual claims if no asset inspection was performed; instead reject unsupported claims.
10. Produce a machine-readable validation result with failure codes and per-case evidence, and block final output publication on any hard failure.

### Contract ambiguities to resolve rather than guess

- The guide shows examples and prose, not a formal JSON Schema: optional keys, additional-key policy, decimal precision/rounding, and every nested required-field set are not fully specified.
- It does not define whether `ad_variant_id` is formally required to be named exactly as such versus the database's `ad_id`; the examples use `ad_variant_id` while evidence tables use `ad_id`. Map and validate to the real ad primary key, preserving the published output key name.
- It does not precisely define which source-ID namespaces are accepted for brief/media records. Build an explicit source registry and use only IDs/locators the submission contract accepts; ask for clarification or use request/ad IDs that genuinely support the claim if no brief ID exists.
- `NULL settles_on` interpretation is described as eligible to be considered settled in the decision rules, not enforced in source data. Null outcome counts have no explicit pending discriminator. Do not mark them confirmed without corroborating context.
- Conflicting or repeated cap versions, total-vs-incremental cap meaning, `remaining_capacity` units, and multiple snapshot selection precedence need explicit handling. The selector and fail-closed policy below prevent guessed selection but do not resolve missing source semantics.
- The guide has no dedicated comparison-level `incomplete` or `incomparable` status and puts detailed arm results in a free-text `finding`. Keep that state internally, render supported facts deterministically, and do not invent a status or nested field; if the required finding cannot be represented without implying completeness, omit it and record the limitation.
- `partial_window` and `projected` have definitions but the data does not supply a universal formula/window completion rule; only emit them with explicit supporting inputs.
- Creative schema example omits fields (for example `reason`, `source_id`) that appear in the worked sample. Keep claims/source attribution validated, but do not assume the example is an exhaustive schema.

## LLM boundary

| Task | LLM allowed? | Deterministic controls / prohibited behavior |
|---|---|---|
| Interpret question and brief | Yes, for constrained extraction of intent, named variants, desired test, supplied formulas/blocks, and ambiguity flags. | Return a typed interpretation with quoted source spans/field origins. Validate against request fields, retrieved IDs and known enums. The model cannot silently resolve conflicting numerical instructions or introduce a new candidate. |
| Retrieve evidence | No autonomous open-ended retrieval. | Python/SQL selects records by verified case/campaign/scope/ad/delivery IDs and cutoff. A model may request only a controlled query plan that the program validates against allow-listed tables/columns and parameterized selectors. |
| Date/status, formulas, metrics | No. | Deterministic code computes cutoffs, confirmed/pending/unavailable state, numerator/denominator, CPO, net value, and projection only under explicit formulas. Model-generated numeric values are ignored/rejected. |
| Eligibility, caps, guardrails | No. | Deterministic hard predicates and selected cap IDs. LLM cannot mark a candidate eligible or relax a limit. |
| A/B pooling and statistical claims | No for calculations or pooling decisions. | Deterministic compatibility checks, aggregation, and provenance. LLM may paraphrase the already-validated finding only. No causal credit unless design isolates the factor. |
| Creative recommendations | Yes, selectively, to describe inspected asset facts or propose a test grounded in the request and actual copy/frame observations. | Only provide actual ad copy, inspected image/frame facts, timestamps, media source path, and validated outcomes. Require source locators. Do not ask the model to invent what unseen media contains or infer conversion lift from visual preference. |
| Allocation / optimization | No. | Deterministic rules or constrained solver; LLM cannot choose amounts, alter constraints, or override validator results. |
| Rationale prose | Optional paraphrase only. | Prefer a deterministic template from validated claim IDs. If LLM prose is enabled, supply only validated claim IDs/facts and require the response to reference allowed claim IDs; validate each rendered claim against that registry. Numeric-string and source-ID scanning alone is not semantic validation. Replace unsupported prose with the deterministic template; never let prose alter the decision. |
| Structured output JSON | No authority over structure or numeric values. | Program constructs typed output objects, serializes JSON and CSV, and validates. If using constrained generation for prose-bearing object fields, parse/validate and discard all model-owned numeric/ID fields. |
| Evaluation | Only qualitative evidence-bound commentary if required. | Hard verdicts, schema, budget, eligibility, evidence IDs, and metrics are computed independently. Model cannot turn a hard failure into pass. |

### Token, cost, cache, and privacy controls

- Use the LLM only for ambiguous request interpretation and selected creative/explanation tasks; skip it for cases with clear deterministic instructions and no relevant creative question.
- Record provider, pinned model snapshot (or explicit alias if snapshots are unavailable), endpoint/API version, decoding parameters (temperature and seed where supported), prompt-template and response-schema versions, normalized input/evidence hash, cutoff, token usage, latency, and cost. Mark unsupported metadata unavailable; never guess it. Do not include API keys, `.env`, or secrets in logs/traces.
- Cache by normalized input content plus provider/model/API/decoding/prompt/schema versions. Include relevant request/brief/evidence IDs, source hashes and cutoff in the key; never reuse an answer across different `as_of` values or modified evidence.
- Bound input to the individual request, relevant brief sections, and selected evidence/asset observations; do not send all databases or all 500 cases.
- Apply per-case and per-run token/cost budgets, bounded retries, timeouts, and a model-off mode. A call failure may remove optional prose/creative detail; it must not change computed metrics or authorize spend.
- Preserve genuine trace exports and provider-reported usage. If usage is unavailable, state that it is unavailable rather than estimating fabricated tokens/cost.

## Indexing, retrieval, and caching strategy

Phase 1 found no declared foreign keys. Existing unique indexes are primarily primary keys, plus unique `(campaign_id, ad_id)` on ads and unique `(delivery_id, event, reported_on)` / `(delivery_id, metric, reported_on)` on report tables. There is no reason to scan full report tables 500 times.

1. **One-pass ingestion:** At the current observed scale, load each SQLite table once from read-only connections; build in-memory maps:
   - `request_by_case_id`: O(N)
   - `scopes_by_case_id`, `scope_by_id`: O(S)
   - `ads_by_campaign_id`, `ad_by_id`: O(A)
   - `deliveries_by_scope_id`, `deliveries_by_ad_id`, `delivery_by_id`: O(D)
   - `outcomes_by_delivery_id`, `secondary_by_delivery_id`: O(R)
   - `ab_rows_by_delivery_id`, `ab_rows_by_comparison_arm`: O(D_ab)
   - `segments_by_delivery_id`: O(D_segment)
   - `limit_versions_by_scope_ad`: O(L) expected grouping; sort within each pair by `(effective_on, reported_on, limit_id)` at total cost `O(sum_p k_p log k_p)`; retain all versions for cutoff selection and ambiguity checks
   - `source_record_by_id`: O(all indexed records); preserve source table/type to avoid namespace collisions.
2. **No source DB indexes are added.** If the dataset grows beyond memory limits, a batched read by known primary key is suitable only when the query uses an existing index prefix. For unindexed join columns, use a one-pass streaming scan/hash join or copy the read-only source into an ephemeral derived store and build indexes there. Never repeatedly full-scan unindexed tables per request and never alter original SQLite files.
3. **Per-request cache:** Cache campaign brief/ad list by `campaign_id`; scopes by `case_id`; selected normalized evidence/metrics by `(case_id, as_of, policy_version)`; cap selection by `(scope_id, ad_id, as_of)`. Cache only immutable evidence-derived results.
4. **Avoid stale temporal reuse:** `as_of`, settlement policy, metric definition, and source file hash are all cache-key parts. A future record must not leak into an earlier cutoff result.
5. **Output/evaluator registry:** Reuse the source-ID registry for existence/type/ownership lookups, but implement metric arithmetic and constraint checks independently of the writer's helper functions. Recompute from raw source rows; do not trust cached or writer-produced metric/decision values.
6. **Cross-run persistence:** Optional local cache files must be disposable, versioned and ignored by Git; do not persist API credentials or modify source data.

## Big-O complexity

Let `T=A+S+D+R+L+B+M` be total catalog rows/assets. `Q` is the number of source rows returned in a request's evidence bundle; `Q_i` is the corresponding bundle size for request `i`. Let `p` range over distinct `(scope_id, ad_id)` pairs and `k_p` be the number of cap versions for pair `p` (`k_i` is the relevant pair's version count for candidate `i`). `G` is the number of A/B arm groups, `C` is the total candidate-placement count, `F` is optimizer constraints, and `J` is the total output size.

| Operation | Indexed expected time | Worst-case / unindexed alternative | Space / notes |
|---|---|---|---|
| Load and validate all `N=500` requests | O(N) | O(N) to read; validation cannot avoid reading each row | O(N) for typed rows and case-ID map |
| Load briefs and ads; retrieve campaign content | One-time O(B+A); per request O(1 + A_i) using campaign map | Repeated scan O(N*(B+A)); filename guesses are not acceptable | O(B+A); require unique explicit campaign mapping |
| Build scope and delivery indices | O(S+D); per request O(1+s_i) to obtain its `s_i` scopes, plus linked rows | Per-request full scans O(N*(S+D)); naive delivery-scope nested join O(S*D) | O(S+D); 1,236 scopes are used by deliveries, 3 are not |
| Join delivery to ad/scope and case/campaign | O(S+D+A) one-pass hash joins | O(D*(S+A)) nested-loop worst case; hash collision worst-case can degrade | O(S+D+A); validates case ownership and campaign consistency |
| Join delivery and outcome/secondary reports | O(D+R) once by delivery ID; per case O(Q_i) | Repeated scans O(N*(D+R)); naive nested join O(D*R) | O(D+R) indices; keep report rows and IDs, not only aggregate values |
| Temporal filter reports | O(R) one pass to cutoff-filter; sort selected rows per delivery/metric at `O(sum_d r_d log r_d)` if ordering is required; lookup O(log r_d + matches) | O(N*R) if every case scans all reports; O(r_d) per lookup if its list is unsorted | Filter dates/status independently. Competing snapshots remain ambiguous absent a source precedence rule; never add them. |
| Select temporal cap versions | O(L) expected grouping plus `O(sum_p k_p log k_p)` to sort versions within `(scope_id,ad_id)` pairs; O(log k_i + v_i) per candidate, where `v_i` is valid match count | O(L) per candidate if scanning; repeated requests O(N*L) | O(L) memory; preserve all IDs and fail closed for competing versions/correction ambiguity |
| Aggregate A/B arms across deliveries | O(D_ab+R_ab) across all rows using comparison/arm maps; O(q) for one arm's `q` deliveries/reports | O(G*(D+R)) rescanning; grouping via nested pair comparisons O(D_ab^2) | O(D_ab+R_ab); pooling validity is a semantic constraint, not merely a complexity issue |
| Calculate primary/secondary metrics | O(Q) for relevant records; O(R) across full dataset once | Naive per-candidate scans O(C*R) | O(number of derived candidates/metrics); exact Decimal math may cost more than primitive arithmetic but remains bounded by input length |
| Evaluate `C` candidates and hard constraints | O(C) after indices/metric bundles; plus report lookup work counted above | O(C*(S+A+L+R)) if each candidate rescans source tables | O(C) candidate decisions and reason/provenance records |
| Deterministic cap filling/ranking | O(C log C) if sorted by objective/tie-break; O(C) if already ordered | O(C^2) repeated selection without sorting/indexing | O(C); deterministic tie-breaks by evidence quality then stable IDs |
| LP budget optimization | Polynomial-time algorithms in model dimensions in theory; practical runtime solver-dependent | No simple small-data guarantee for a particular solver; ill-conditioned/infeasible input can fail | Variables O(C), constraints O(F); solver matrices O(C+F) sparsely or O(CF) dense |
| MILP/block optimization | Instance-dependent | Worst-case exponential in integer decision variables (up to O(2^C) branch choices) | Keep model small, time-limited, independently validate result |
| Validate `E` evidence references | O(E) expected with source-ID hash registry, plus O(1) type/ownership checks each | O(E*T) if every ID performs a full source scan; hash pathological worst case higher | O(T+E) registry/provenance space |
| Generate and validate all output rows | O(N+J+E) to build, serialize, parse, and inspect outputs | O(N*R) if validator re-scans tables per row; bound JSON size and validate via indexed registry | O(N+J) output plus parsed rows; stream row writing if memory constrained, but publish atomically only after global checks |
| Selectively inspect creative assets | O(V) asset reads/frames plus model cost, not a scan of all 88 assets per case | O(N*M) if every case opens every asset; video decode cost depends on file duration/codec | Cache by asset content hash + timestamp + inspector/model version; never cache unsupported content claims |

The recommended implementation is linear in total source rows for ingestion/index construction, plus the total relevant per-case evidence and candidate work. At the observed scale, full in-memory maps are modest and simpler than 500 repeated SQL scans. Database table scans should be a one-time deliberate operation only.

## Risks, unresolved decisions, and design gates

| Risk / question | Evidence / impact | Required handling before or during implementation |
|---|---|---|
| Sample citation coverage is incomplete | `case_01` omits delivery IDs for three spends and `outcome-report_08` for Seattle text's $10 primary metric; sample also omits `scope_110`. | Corrected: every metric, allocation, guardrail, comparison, and creative claim must cite its actual source rows; the sample is not a citation oracle. |
| A/B arm has multiple deliveries | 14 arm groups contain two delivery records; summing incompatible/repeated snapshots can double-count. | Corrected: audit all 14; pool each metric only when compatible and additive; keep primary/secondary statuses separate; otherwise retain IDs and mark the internal result incomplete/incomparable. |
| Temporal cap duplicates and units | 194 `(scope_id, ad_id)` pairs have multiple temporal rows; `remaining_capacity` is nullable INTEGER and no unit is declared. | Corrected selector filters both effective/report dates, applies declared effective-date/report-date precedence, records all candidate IDs, and fails closed on correction/conflict ambiguity. `remaining_capacity` remains unusable as USD absent a unit definition. |
| Null report semantics | Many outcome/secondary counts and settlement dates are NULL; schemas do not encode a universal null reason. | Corrected status table keeps null distinct from measured zero, applies the audited null-settlement allowance only to non-null usable values absent contrary evidence, and requires expected-result evidence for pending; otherwise unavailable. Null-count intent remains data-dependent. |
| Report revision precedence | Unique `(delivery_id,event,reported_on)` permits multiple dates/snapshots. | Unresolved: no source establishes whether later records revise or add to earlier rows. Until specified, do not choose “latest wins” or sum; expose unavailable/incomplete with all IDs. |
| Scope/ad cap meaning | Some caps are absent, scope cap nulls are common, and limit reason can describe additional spend. | Corrected model has one aggregate scope cap across selected ads plus exact pair caps, and applies only explicit USD limits. Unresolved total-vs-incremental meaning blocks allocations that rely on the ambiguous cap. |
| CPO and future response | Historical spend/outcome ratio is not automatically a marginal future response curve. | Corrected: historical metrics are descriptive only. Future-response objectives require an explicit request-authorized formula and are reported as projected; otherwise no unsupported forecast/allocation. |
| Shared placement budget | Multiple ads can be candidates in one scope, but a per-candidate upper bound alone does not enforce the scope cap. | Corrected: `sum_a x_(k,s,a) <= S_ks` is an explicit aggregate constraint, independently of exact ad-pair caps. |
| Zero denominator exception | Decision rules allow a settled zero numerator to support “confirmed zero,” but the JSON guide does not state whether a rate can be defined at denominator zero. | Unresolved: preserve a measured zero numerator as a count when supported; the percentage remains null/unavailable and `meets_limit=null` because division is undefined. Seek owner/source clarification before any alternate interpretation. |
| Brief/media source IDs | Brief files have explicit campaign IDs; media path is in `ads`, not a standalone DB record ID. Output says source record ID but exact accepted namespace for paths/briefs is not fully formalized. | Maintain a source registry with actual paths/IDs and validate against the challenge's accepted references; do not mint synthetic IDs. |
| JSON examples are not a formal schema | Nested optional fields and money precision are under-specified; worked sample includes keys not in the guide's illustrative creative object. | Corrected validator enforces documented required keys/types and semantics only; extra/optional keys remain permitted. Precision/rounding and closed-schema policy remain unresolved. |
| Incomplete comparison representation | `comparisons_json` has no documented incomplete/incomparable status; per-arm detail is in free text. | Keep internal completeness state and per-metric statuses; render findings deterministically. Do not invent status/keys. If the required distinction cannot be represented without implying completeness, omit the finding and retain the limitation. |
| Input header order | Phase 1 loader currently checks required header sets but allows reordered columns. | Phase 3 output writer/validator must enforce exact required output order regardless of loader behavior. |
| Media analysis | Catalog validates file references, but Phase 1 does not perform vision analysis. | Inspect only relevant assets; record actual observation, path/hash, and original-video timestamp. No invented visual facts. |
| Trace and usage completeness | Historical session-start placeholders exist; real `agent-trace.zip` is not present. | Follow exact append-only `AGENTS.md` labels; record unavailable metadata without placeholder values. Export genuine traces only after sessions close. Never fabricate model usage, trace, or transcripts. |
| Fractional CPO and fixed-fee activation | CPO is a ratio; a plain LP does not generally optimize it, and an unlinked binary can evade a fee. | Corrected in the solver formulation: use linear-fractional programming only under its stated continuous/positive-denominator conditions; use a globally solved fractional-MIP or exact discrete model when source rules require it. Link fee activation to source-defined allocation/trigger rules or fail closed. |
| Currency and solver precision | SQLite `REAL` does not retain original lexical decimal precision; CSV budget remains text; output rounding is unspecified. | Corrected in the M10 normalization policy: preserve raw values; canonicalize finite SQLite floats with `Decimal(str(value))` without claiming precision recovery; perform financial checks in Decimal; do not quantize or round without an authoritative rule; independently revalidate solver candidates and budget conservation. |
| LLM reproducibility | Model aliases, API versions, and sampling settings may change output. | Record actual provider/model/API/decoding versions, input hash, prompt/schema versions, and evidence hash. If metadata is unavailable, state that; model-free deterministic output remains authoritative. |

## Phase 3 readiness recommendation

**Request a final independent architecture review before Phase 3.** This revision defines the solver and numeric normalization policies, but does not authorize implementation to guess unresolved source semantics or output precision. Phase 3 must implement indexed retrieval, `as_of`/status normalization, metric provenance, guardrails, and the independent validator first. Do not enable allocations that depend on unresolved cap, null/snapshot, source-ID, pooling, fee-trigger, solver-certification, or output-rounding semantics; keep those cases fail-closed with budget unallocated or block publication when the output would misstate a required value. Do not enable model-driven creative claims without verified asset inspection. No ambiguity may be “resolved” by an LLM guess.
