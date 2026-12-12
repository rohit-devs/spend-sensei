# Phase 2.5 — Resolve the Three Phase 3 Gates

## Executive result

**Phase 3 is not authorized. Final gate verdict: REJECT.**

The read-only audits verified all eight SQLite schemas, analyzed the 500 scored requests, and reconstructed both arms and all delivery/report rows for the 14 multi-delivery A/B comparisons. A finite, source-defined booking example can be globally certified by enumeration. That does not certify a general solver for the 500 requests: the source supplies no future-response function for the 418 `cost_per_outcome` requests, no general solver implementation exists, and many other requests do not authorize a future projection. Output precision is not specified in the authoritative submission contract. Those two gates remain blocked.

The A/B audit is complete as an evidence classification. Pooling is supported only for six groups whose assignment notes explicitly establish disjoint eligible subjects and whose observed ads, scopes, metric definitions, dates, and reports are compatible. Seven groups are not valid full-arm comparisons for stated cohort, eligibility, overlap, or disjointness reasons; one has a pending primary metric. `ab-test_161` has a usable corrected primary count but unresolved secondary snapshots, so it cannot establish a full guardrail-qualified winner.

Source contracts and prior evidence reviewed: [Phase 2 architecture](./PHASE2_ARCHITECTURE.md), [decision rules](./DECISION_RULES.md), [Phase 1 database map](./DATABASE_MAP.md), [Phase 1 relationship map](./PHASE1_RELATIONSHIP_MAP.md), [Phase 1 final audit](./PHASE1_FINAL_AUDIT.md), [output JSON guide](../dataset/output_json.md), [problem statement](../problem_statement.md), and [submission requirements](../SUBMISSION.md). Actual request and report evidence was re-read from the read-only source CSVs and SQLite databases.

## 1. SQLite inspection failures and resolution

### Environment and database access

The verified working directory was `C:\New folder\hackerrank-orchestrate-december26`. `python` resolved to `C:\Users\rohit\AppData\Local\Programs\Python\Python312\python.exe` (Python 3.12.10); `sqlite3` was available from the standard library with SQLite runtime 3.49.1. Eight `.sqlite` files were found in `dataset/`.

The standalone audit opened each database using a `mode=ro` URI and set `PRAGMA query_only=ON`. It inspected `sqlite_master`, `PRAGMA table_info`, `PRAGMA foreign_key_list`, `PRAGMA index_list`, `PRAGMA index_info`, and exact `COUNT(*)`. All eight inspections completed; the one-table-per-database schemas and row counts are:

| Database.table | Rows | Columns and declared types | Primary key |
|---|---:|---|---|
| `ab_tests.sqlite.ab_tests` | 210 | `comparison_id TEXT`, `arm_id TEXT`, `delivery_id TEXT`, `assignment_method TEXT`, `changed_element TEXT`, `held_fixed TEXT`, `reported_on TEXT` | `(comparison_id, arm_id, delivery_id)` |
| `ad_limits.sqlite.ad_limits` | 792 | `limit_id TEXT`, `scope_id TEXT`, `ad_id TEXT`, `max_spend_usd REAL`, `remaining_capacity INTEGER`, `effective_on TEXT`, `reported_on TEXT`, `reason TEXT` | `limit_id` |
| `ads.sqlite.ads` | 221 | `ad_id TEXT`, `campaign_id TEXT`, `ad_copy TEXT`, `cta TEXT`, `media_path TEXT`, `ad_source TEXT`, `brand TEXT` | `ad_id` |
| `case_scopes.sqlite.case_scopes` | 1,239 | `scope_id TEXT`, `case_id TEXT`, `country TEXT`, `region TEXT`, `audience TEXT`, `platform TEXT`, `channel TEXT`, `device TEXT`, `os TEXT`, `language TEXT`, `age_band TEXT`, `eligible INTEGER`, `max_spend_usd REAL` | `scope_id` |
| `delivery_report.sqlite.delivery_report` | 2,155 | `delivery_id TEXT`, `scope_id TEXT`, `delivery_date TEXT`, `impressions INTEGER`, `clicks INTEGER`, `interactions INTEGER`, `video_starts INTEGER`, `spend_usd REAL`, `ad_id TEXT` | `delivery_id` |
| `outcome_reports.sqlite.outcome_reports` | 4,571 | `report_id TEXT`, `delivery_id TEXT`, `event TEXT`, `stage TEXT`, `count INTEGER`, `reported_on TEXT`, `settles_on TEXT`, `measurement_definition TEXT` | `report_id` |
| `secondary_reports.sqlite.secondary_reports` | 2,193 | `report_id TEXT`, `delivery_id TEXT`, `metric TEXT`, `numerator INTEGER`, `denominator INTEGER`, `window_days INTEGER`, `reported_on TEXT`, `settles_on TEXT` | `report_id` |
| `video_segment_metrics.sqlite.video_segment_metrics` | 594 | `segment_report_id TEXT`, `delivery_id TEXT`, `segment_start_ms INTEGER`, `segment_end_ms INTEGER`, `playbacks_at_start INTEGER`, `playbacks_at_end INTEGER`, `cta_clicks INTEGER`, `reported_on TEXT` | `segment_report_id` |

No declared foreign keys were found. The above read-only schema results agree with the audited source map; joins remain logical ID joins.

### Exact failure evidence and fix

The retained root log records that an earlier cross-database join failed because independent connections had not attached the other database, but it does not preserve that historical invocation's complete traceback. I cannot truthfully reconstruct that missing traceback. A controlled reproduction against the current read-only database captured the same failure mode:

```text
Traceback (most recent call last):
  File "<temporary read-only audit script>", line 57, in <module>
    con.execute('SELECT d.delivery_id, s.scope_id FROM delivery_report AS d '
                'JOIN case_scopes AS s ON s.scope_id=d.scope_id').fetchall()
sqlite3.OperationalError: no such table: case_scopes
```

The query ran on the `delivery_report.sqlite` connection, where `case_scopes` is not a table. The repair was not to retry that query: each SQLite file was opened read-only, its rows were retrieved by table, and logical joins were performed through validated in-memory ID maps. A properly read-only `ATTACH DATABASE` with a valid URI is another option, but was not needed for this audit.

The earlier audit history also mentions a Windows console Unicode-output failure while displaying Marathi assignment text; its exact historical traceback is not retained. The standalone audit avoided that output failure by configuring UTF-8/backslash replacement and serializing non-ASCII text with JSON ASCII escapes. A separate temporary *summary parser* initially exited 1 with `ValueError: not enough values to unpack (expected 3, got 2)` because it expected three tab-separated fields although the audit emitted two. That was a parser-format error, not a SQLite failure; the parser was corrected and the data was re-read successfully. All temporary audit scripts were removed after use. No SQLite database was modified.

## 2. Solver certification against requests and decision rules

### Request census and supported objective families

The read-only CSV scan found 500 unique scored requests:

| Objective | Requests | Source-authorization finding |
|---|---:|---|
| `cost_per_outcome` | 418 | The request's objective identifies the historical metric, but the requests do not state a general future `Q(x)` response curve. A historical CPO is not, by itself, an authorized marginal outcome forecast. |
| `net_value` | 52 | A subset contains explicit signed contribution and booking/projection terms. Others do not supply a complete future response and cost formula. |
| `max_confirmed_outcomes` | 30 | Ten requests contain the explicit historical-ratio/floor projection rule; two others provide fixed projected options in the question. The remainder cannot be projected merely from the objective label. |

Text review found ten repeated net-value request formulas and ten repeated max-outcome booking formulas. The max-outcome formula explicitly projects `floor(quoted booking * qualifying outcomes / historical spend)` for a stated delivery. Two other max-outcome requests (`case_293`, `case_442`) provide their own fixed option outcome/install/uninstall values, prohibit prorating, and describe a bundle that overlaps the standalone options. Those are finite option-selection problems, not continuous response curves. A deterministic scan found six one-time setup-fee mentions (`case_121`, `case_153`, `case_182`, `case_374`, `case_414`, `case_598`); each concerns the *separate proposed test* after rollout, not a fixed fee triggered by rollout spend. No source supports adding those fees to a rollout CPO numerator or introducing a rollout-fee activation binary.

A full scan of all 500 request questions found the explicit historical outcome-per-dollar/floor formula only in the ten `max_confirmed_outcomes` and ten `net_value` rows above; none of the 418 `cost_per_outcome` questions states that formula. This is a text-level result, not a claim that no human could infer an intended policy. Whether the objective label authorizes historical CPO as a *future* marginal response is unresolved and must be answered by the challenge owner before claiming those allocations are optimized.

The scan does not turn unstructured text into authorization: a request that does not supply or clearly authorize the required formula remains unsupported. In particular, the `cost_per_outcome` label and historical spend/outcome reports do not establish that future outcomes scale linearly with new spend. Historical CPO can be reported; it cannot be claimed as a globally optimized future CPO without an authorized future-response model or direct deterministic option rule.

### Mathematically valid model and certification limits

For request `k`, let `B_k` be its budget, `x_i >= 0` the new allocation to eligible placement `i`, and `u_k >= 0` the unallocated amount:

```text
sum_i x_i + u_k = B_k
x_i = 0 for an ineligible, unready, or unsupported candidate
sum_(i in scope s) x_i <= S_ks                    (shared scope cap)
x_i <= P_ksa                                      (exact scope/ad cap)
```

Each cap must be temporally selected, source-backed, and expressed on an applicable USD basis. A pending secondary guardrail, ambiguous cap, or unsupported metric sets the candidate's spend to zero. A combined rate guardrail with positive denominators is checked without division as `100 * sum(numerator) <= limit * sum(denominator)` for a `<=` limit. A `>=` constraint reverses the inequality. A zero denominator has no defined rate and cannot establish pass/fail.

For source-authorized projections, define `Q_i(x_i)` as projected qualifying outcomes and `Q(x)=sum_i Q_i(x_i)`. `max_confirmed_outcomes` can maximize `Q(x)` only when the request actually authorizes a projection; forecast output must be `projected`, not `confirmed`. `net_value` can optimize only the signed contribution and explicit per-unit/fixed costs supplied by the request, with no double counting. Historical counts and CPO remain descriptive.

For a request that explicitly supplies the relevant units and formula, a representative net-value objective is:

```text
maximize sum_i ((v_i - g_i) * Qhat_i(x_i) - x_i) - sum_i F_i*y_i
```

Here `v_i` is a signed USD contribution per qualifying outcome, `g_i` is an explicitly separate per-outcome incentive, and `F_i` is a fixed USD fee only if the request makes it part of rollout net value. Omit any term that is missing, unit-ambiguous, already included in another signed amount, or not authorized by that request. A fee binary is valid only with a source-defined trigger and minimum:

```text
m_i*y_i <= x_i <= U_i*y_i,  y_i in {0,1}
```

No positive-spend epsilon may be invented. In the actual request set, the six one-time fees are for a separate proposed test, so they are not `F_i` terms in rollout net value or CPO.

For a continuous linear-fractional problem with affine numerator `C(x)=c_0+c^T x` and denominator `Q(x)=q_0+q^T x`, the exact Charnes-Cooper transform is:

```text
t = 1 / Q(x),  z = t*x
minimize  c^T z + c_0*t
subject to A*z <= b*t                       (transform each linear constraint)
           q^T*z + q_0*t = 1
           t >= 0
```

This is an LP with the same optimum only when the feasible set is continuous and bounded, `Q(x)` is strictly positive throughout the ratio domain, and the optimum is attained. Integer variables, binary option/activation variables, or a `floor` response invalidate the plain continuous transformation. Zero-outcome plans have undefined CPO; do not score them as zero, admit them into the ratio domain, or introduce an arbitrary epsilon. If no positive-outcome feasible plan exists, CPO is unavailable and budget is withheld.

For finite source-defined choices, exhaustive enumeration is a globally certifiable alternative: evaluate each legal option exactly, discard infeasible/ineligible or zero-outcome choices, compare the actual request-defined objective, then apply deterministic stable-ID tie-breaking. For an integer/fixed-fee fractional model not amenable to finite enumeration, a fractional-MIP method is valid only if its domain has a source-supported positive denominator bound, every subproblem is globally solved, and convergence/optimality residuals are checked. No such solver implementation or run exists in this repository audit; writing down the ratio does not certify it.

Discrete source rules must be modeled directly. For fixed blocks `j`, use `z_j in {0,1}`, `x_j = b_j*z_j`, source-required at-most-one constraints such as `sum_j z_j <= 1`, budget/cap constraints, and any request-defined overlap exclusion. `case_293`/`case_442` require explicit incompatibility constraints between the bundle and overlapping standalone options; they cannot be prorated. A generic fixed-fee binary is not warranted by the six setup-fee prompts because those fees belong to a separate test-cost calculation. If an actual rollout fee trigger exists, it needs a source-defined activation rule and minimum/block amount; `any positive spend` cannot be represented with an invented epsilon.

Unallocated budget is an explicit decision variable; deterministic ties are resolved by the request's stated priority, then supported projected outcome/net value, then stable `(scope_id, ad_id)` or option ID order. If the source allows no spend, `x=0, u=B` is a feasible safe plan. If a hard source requirement makes every plan infeasible, report an explicit blocking infeasibility rather than fabricate a success-shaped allocation.

### Worked certification example: actual `case_54`

The request row in `marketing_requests.csv` is `case_54`, campaign `campaign_09`, `as_of=2026-03-26`, budget `$160`, objective `max_confirmed_outcomes`, event `retained_eligible_fold8_switcher_order`, secondary `eligible_fold8_return_rate <= 10%`. It explicitly says to select at most one complete booking, prohibit partial blocks, project with the same-delivery historical outcome/spend ratio, and round the projected count down.

Read-only source evidence:

| Option | Delivery/history and outcome | Secondary | Eligibility/cap |
|---|---|---|---|
| `ad_41` | `scope_336` is eligible. `delivery_825` spend is SQLite `REAL` 1453.08. `outcome-report_1651` reports 228, but `outcome-report_1654` (reported 2026-03-18) explicitly says “Signed review replacing the cumulative snapshot” and gives 108 retained orders; select 108, do not add 228 and 108. | `secondary-report_894`: 90/1180, reported 2026-03-18, null settlement. Exact guardrail check: `100*90 <= 10*1180`. | `scope_336.max_spend_usd=160.0`. `ad-limit_713` is the signed full-block quote `$150`, effective/reported 2026-03-25. Older `ad-limit_714` is `$156` and explicitly provisional/superseded. |
| `ad_42` | `scope_336` is eligible. `delivery_826` spend is 1453.08. `outcome-report_1653`: 156 retained orders, reported 2026-03-16. | `secondary-report_895`: 72/972, reported 2026-03-17. Exact check: `100*72 <= 10*972`. | `ad-limit_715` is the signed full-block quote `$71`, effective/reported 2026-03-25. |
| Excluded scope | `scope_337` is Seoul with `eligible=0` and no supported cap. | Not a candidate. | Exclude regardless of any outcome evidence. |

The SQLite `REAL` spend value normalizes reproducibly to `1453.08` through `Decimal(str(value))`; the calculation below is exact against that normalized value, not a recovery of the original SQLite decimal spelling. The counts are non-null, reported by cutoff, and have null `settles_on`; the decision rules allow those values as settled absent contrary pending evidence. The two secondary tests pass at the requested limit. The request creates exactly three relevant plans: no block, the `$150` `ad_41` block, or the `$71` `ad_42` block. With the explicitly requested floor:

```text
Qhat_41 = floor(150 * 108 / 1453.08)
        = floor(1,620,000 / 145,308) = 11
Qhat_42 = floor(71 * 156 / 1453.08)
        = floor(1,107,600 / 145,308) = 7
```

The exact finite enumeration gives `11 > 7 > 0`: choose `ad_41`, allocate `$150`, leave `$10` unallocated. This obeys the `$160` request/scope cap, the `$150` pair cap, and one-block rule. The projected count is `projected`, never “confirmed.” This proves global optimality for this two-option request because every permitted choice was enumerated; it does not certify a general solver or authorize use of the same formula for requests that do not state it.

## 3. Authoritative output precision

No authoritative output precision or rounding convention was found in `problem_statement.md`, `SUBMISSION.md`, `dataset/output_json.md`, `AGENTS.md`, `DECISION_RULES.md`, or the source data dictionary/database map. The only explicit rounding instruction is in the decision rules and several individual requests: floor a *projected count* to a whole outcome. That does not define precision for CPO, percentage rates, continuous allocations, or USD output fields.

The worked sample's `3.33` for `1/30 * 100` is an example, not a documented global scale or rounding mode. The output guide's JSON number examples likewise do not prescribe decimal places. Therefore the output precision gate is **BLOCKED**; no rounding convention is invented.

Safe internal policy:

- Parse CSV money directly from preserved decimal text into `Decimal`.
- SQLite `REAL` values arrive as binary floats. A deterministic `Decimal(str(value))` canonicalization is usable for repeatable calculations but **does not restore decimal precision lost in SQLite storage**. Keep the original value/type and normalized decimal string; reject non-finite values.
- Use `Decimal` or exact integer/rational arithmetic for monetary sums, caps, budget conservation, and ratios. Retain an exact ratio as numerator/denominator internally. Do not mix in binary float arithmetic, quantize to cents, or silently round.
- Serialize only finite values that are exact under the authoritative contract. If a required rate/CPO or continuous allocation is non-terminating, block publication until an owner-supplied precision rule exists. A numeric JSON field cannot safely carry an exact rational such as `1/30`; do not emit a guessed decimal.

Consequently, a full output cannot safely be finalized for any case requiring a non-terminating rate/CPO or non-terminating allocation. Finite source quotes, integer projected outcomes, and exact terminating ratios can still be represented internally; they do not resolve the general output requirement.

## 4. Full A/B audit: 14 multi-delivery groups

### Method and status convention

`ab_tests` has 210 rows; the 14 audited comparisons each have three rows: one `arm_01` delivery and two `arm_02` deliveries. The comparison ID suffix maps to a scored request (`ab-test_107` to `case_107`, etc.); the relationship was verified against actual request, scope, delivery, and ad rows. For every listed delivery, the scope's `case_id` equals that request, the ad belongs to its campaign, and `ad_source='campaign'`.

Metric formulas are CPO = that delivery's spend / exact matching success-event count; secondary percent = `100*numerator/denominator`. `C` means confirmed under the cutoff rule (reported by `as_of`, non-null, no later settlement); `P` means pending; `U` means unavailable/ambiguous. Fractions below are exact inputs, not rounded percentages. An arm sum is accepted only where assignment evidence supports disjoint/additive records and the definitions/windows match. An unaccepted sum is deliberately not calculated as a result.

Actual variant rows in `ads` were checked against `changed_element` and `held_fixed`: all 14 have one campaign/brand, the same CTA and media across arms, and the intended ad-copy difference (for the Amul language tests, English versus Marathi copy). The invalid comparisons below fail because of their actual assignment/cohort/report evidence, not because the intended creative difference was absent.

| Comparison / request / cutoff | Assignment, varied and held fixed; deliveries and scopes | Primary metric evidence and calculation | Secondary evidence and calculation | Comparison disposition |
|---|---|---|---|---|
| `ab-test_107` / `case_107` / 2026-03-27 | A: `delivery_573`, `ad_41`, `scope_160`; B: `delivery_574`,`delivery_575`, `ad_156`, same scope. Assignment says one eligible assignment per subject across arms, treatment batches use the same roster with disjoint subjects and distinct eligible event keys. B adds “See what happens to your group chats…”; offer/CTA/media/body/market/channel/dates and matched window held fixed. | A `outcome-report_1202`: 80; spend 582.48; CPO `582.48/80`. B `outcome-report_1204` 40 + `_1206` 128 = 168; spend 349.44 + 233.04 = 582.48; pooled CPO `582.48/168`. C. | A `secondary-report_664`: 48/552. B `_665`: 48/600 + `_666`: 32/336 = 80/936. C; both meet `<=10%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both secondary rates pass. This does not authorize projecting future response from CPO. |
| `ab-test_161` / `case_161` / 2026-09-26 | A: `delivery_647`, `ad_92`, `scope_208`; B: `_648`,`_649`, `ad_173`, same scope. B adds the Air Monarch size cue; copy/CTA/media/market/channel/date/window otherwise held fixed. Assignment notes a deduplicated roster/no replacements. | A `outcome-report_1350`: 65; spend 638.85; `638.85/65`. B `_1352`: 30 and `_649` reports: `_1354` 90, then `_5217` 83. `_5217` explicitly documents signed return reconciliation removing seven returns from 90; it replaces, not adds to, `_1354`. B total = 30+83=113; spend 383.35+255.50=638.85; `638.85/113`. C under that explicit revision note. | A `secondary-report_741`: 50/535. B `_742`: 30/330; `_649` has `_743`: 20/215 and `_2500`: 27/215. Both `_649` snapshots are cutoff-visible and no secondary revision/supersession rule is stated. Mark that delivery's secondary `U`; no full B rate or guardrail pass. | **Partial only; no winner.** Do not apply a blanket “latest wins”; the primary source has an explicit signed replacement, secondary does not. |
| `ab-test_219` / `case_219` / 2026-06-05 | A: `delivery_539`, `ad_13`, `scope_137`; B: `_540` same scope and `_541`, `scope_139`. B adds pickup-time copy; however notes say automatic expansion/refill left the assigned first-install roster and changed the audience. `scope_139.eligible=0`. | A `outcome-report_1134`: 104; spend 880.16; `880.16/104`. B `_1136`: 48 on `_540` (spend 528.08); `_1138`: 144 on `_541` (spend 352.08). Both counts C per delivery; no arm sum. | A `_629`: 88/1008. B `_630`: 32/400; `_631`: 32/320, the latter from ineligible scope. C per record; no arm rate. | **Invalid full comparison; do not pool or use `_541`.** Changed audience and ineligible refill defeat comparability. |
| `ab-test_355` / `case_355` / 2026-11-14 | A: `delivery_707`, `ad_139`, `scope_248`; B: `_708`,`_709`, `ad_187`, same scope. Assignment explicitly confirms distinct eligible subjects/event keys and disjoint treatment batches. B adds a workflow-verification sentence; offer/CTA/media/body/market/channel/dates/window fixed. | A `outcome-report_1470`: 65; spend 425.85; `425.85/65`. B `_1472`: 30 + `_1474`: 90 = 120; spend 255.50+170.35=425.85; `425.85/120`. C. | A `secondary-report_805`: 30/276. B `_806`: 30/270 + `_807`: 25/255 = 55/525. C; both `<=12%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both guardrails pass. |
| `ab-test_412` / `case_412` / 2026-06-05 | A: `delivery_535`, `ad_13`, `scope_135`; B: `_536`,`_537`, `ad_146`, same scope. Assignment confirms disjoint subjects/event keys. B adds pickup-time copy; offer/CTA/media/body/market/channel/dates/window fixed. | A `outcome-report_1126`: 104; spend 880.16; `880.16/104`. B `_1128`: 48 + `_1130`: 144 = 192; spend 528.08+352.08=880.16; `880.16/192`. C. | A `secondary-report_625`: 88/1008. B `_626`: 32/400 + `_627`: 32/320 = 64/720. C; both `<=10%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both guardrails pass. |
| `ab-test_449` / `case_449` / 2026-09-26 | A: `delivery_643`, `ad_92`, `scope_206`; B: `_644`,`_645`, `ad_173`, same scope. Assignment confirms disjoint eligible subjects/event keys. B adds the Air Monarch size cue; offer/CTA/media/body/market/channel/dates/window fixed. | A `outcome-report_1342`: 65; spend 638.85; `638.85/65`. B `_1344`: 30 + `_1346`: 90 = 120; spend 383.35+255.50=638.85; `638.85/120`. C. | A `secondary-report_737`: 50/535. B `_738`: 30/330 + `_739`: 20/215 = 50/545. C; both `<=10%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both guardrails pass. |
| `ab-test_457` / `case_457` / 2026-05-22 | A: `delivery_617`, `ad_71`, `scope_189`; B: `_618`,`_619`, `ad_167`, same scope. Assignment confirms disjoint subjects/event keys. B adds Panchvati-specific copy; offer/CTA/media/body/market/channel/dates/window fixed. | A `outcome-report_1290`: 48; spend 352.23; `352.23/48`. B `_1292`: 24 + `_1294`: 57 = 81; spend 211.32+140.91=352.23; `352.23/81`. C. | A `secondary-report_710`: 30/327. B `_711`: 15/180 + `_712`: 12/141 = 27/321. C; both `<=10%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both guardrails pass. |
| `ab-test_52` / `case_52` / 2026-05-22 | A: `delivery_621`, `ad_71`, `scope_191`; B: `_622` in `scope_191` and `_623` in `scope_193`, `ad_167`. B adds Panchvati-specific copy, but assignment says supplemental QR batch contains repeat shoppers and no cross-list shopper key is signed off; `_623` has `eligible=0`. | A `outcome-report_1298`: 48; spend 352.23; `352.23/48`. B `_1300`: 24 on `_622` (211.32); `_1302`: 57 on `_623` (140.91). C per delivery; do not sum. | A `secondary-report_714`: 30/327. B `_715`: 15/180; `_716`: 12/141, with `_716` in ineligible scope. C per record; no arm rate. | **Invalid full comparison; do not pool or use `_623`.** Repeat-shoppers/unknown overlap and ineligible scope prevent comparison. |
| `ab-test_541` / `case_541` / 2026-11-14 | A: `delivery_711`, `ad_139`, `scope_250`; B: `_712` in `scope_250`, `_713` in `scope_252`, `ad_187`. B adds a workflow-verification sentence. Assignment says retry uses an unlinked roster; completion IDs cannot be joined to original subject keys; `_713` has `eligible=0`. | A `outcome-report_1478`: 65; spend 425.85; `425.85/65`. B `_1480`: 30 on `_712` (255.50); `_1482`: 90 on `_713` (170.35). C per delivery; do not sum. | A `secondary-report_809`: 30/276. B `_810`: 30/270; `_811`: 25/255, with `_811` in ineligible scope. C per record; no arm rate. | **Invalid full comparison; do not pool or use `_713`.** Unlinked retry and ineligible scope defeat comparability. |
| `ab-test_565` / `case_565` / 2026-08-28 | A: `delivery_693`, `ad_131`, `scope_239`; B: `_694`,`_695`, `ad_184`, same scope. Assignment confirms disjoint eligible subjects/event keys. B adds a sandbox draft/publish sentence; offer/CTA/media/body/market/channel/dates/window fixed. | A `outcome-report_1442`: 55; spend 615.90; `615.90/55`. B `_1444`: 25 + `_1446`: 85 = 110; spend 369.55+246.35=615.90; `615.90/110`. C. | A `secondary-report_791`: 28/315. B `_792`: 30/355 + `_793`: 20/215 = 50/570. C; both `<=10%`. | **Valid pooled comparison.** B has lower historical CPO at equal spend; both guardrails pass. |
| `ab-test_58` / `case_58` / 2026-08-28 | A: `delivery_697`, `ad_131`, `scope_241`; B: `_698`,`_699`, `ad_184`, same scope. B adds a sandbox draft/publish sentence. Assignment says publisher checks for both treatment batches remain open, including migrated draft IDs; do not call the whole arm settled. | A `outcome-report_1450`: 55; spend 615.90; `615.90/55`, C. B `_5213` for `_698` and `_5215` for `_699` have null counts, reported 2026-08-28, settle 2026-09-01: P. `_5214` (17) and `_5216` (48) are reported 2026-09-01, after cutoff, so exclude. No treatment CPO/arm outcome total. | A `secondary-report_795`: 28/315, C. B `_796`: 30/355 and `_797`: 20/215, each C separately (reported 2026-06-04); no pooled rate asserted. | **Incomplete; no winner.** Preserve pending primary and exclude future values; secondary confirmation does not repair it. |
| `ab-test_596` / `case_596` / 2026-03-27 | A: `delivery_577`, `ad_41`, `scope_162`; B: `_578` in `scope_162`, `_579` in `scope_164`, `ad_156`. B adds Fold8 group-chat copy, but assignment cannot clear household overlap and says the second cohort only contains opt-in responders; `_579` has `eligible=0`. | A `outcome-report_1210`: 80; spend 582.48; `582.48/80`. B `_1212`: 40 on `_578` (349.44); `_1214`: 128 on `_579` (233.04). C per delivery; do not sum. | A `secondary-report_668`: 48/552. B `_669`: 48/600; `_670`: 32/336, with `_670` in ineligible scope. C per record; no arm rate. | **Invalid full comparison; do not pool or use `_579`.** Household overlap and cohort/scope mismatch prevent comparison. |
| `ab-test_638` / `case_638` / 2026-05-22 | A: `delivery_2468`, `ad_71`, `scope_1453`; B: `_2469`,`_2470`, `ad_188`, same scope. Randomized Marathi-language arm; actual `ad_copy` is Marathi in B; CTA/media/placement/audience/date/offer held fixed. Assignment says treatment has multiple deliveries but supplies no distinct subject-key or disjointness evidence. | A `outcome-report_5172`: 16; spend 115.62; `115.62/16`. B `_5174`: 8 on `_2469` (69.37); `_5176`: 19 on `_2470` (46.25). C per delivery; do not aggregate. | A `secondary-report_2479`: 10/109. B `_2480`: 5/60; `_2481`: 4/47. C per delivery; no aggregate rate. | **Not poolable; no full-arm winner.** Randomization is stated, but arm-level treatment additivity/disjointness is not established. |
| `ab-test_639` / `case_639` / 2026-05-22 | A: `delivery_2472`, `ad_71`, `scope_1455`; B: `_2473`,`_2475`, `ad_188`, same scope. Randomized Marathi-language arm; actual `ad_copy` is Marathi in B; CTA/media/placement/audience/date/offer held fixed. Assignment says treatment has multiple deliveries but supplies no distinct subject-key or disjointness evidence. | A `outcome-report_5180`: 16; spend 115.62; `115.62/16`. B `_5182`: 8 on `_2473` (69.37); `_5186`: 19 on `_2475` (46.25). C per delivery; do not aggregate. | A `secondary-report_2483`: 10/109. B `_2484`: 5/60; `_2486`: 4/47. C per delivery; no aggregate rate. | **Not poolable; no full-arm winner.** Randomization is stated, but arm-level treatment additivity/disjointness is not established. |

All cited outcomes and secondary rows above were joined by actual `delivery_id` and exact request `success_event`/`secondary_metric`; reports were checked against the request cutoff and settlement fields. Every A/B design row was reported on or before its request cutoff. For confirmed rows with null `settles_on`, the decision rule's null-settlement allowance applies only because the measured value is non-null and no contrary pending evidence exists. No pending or ineligible value was treated as zero.

The six groups eligible for pooling are `_107`, `_355`, `_412`, `_449`, `_457`, and `_565`. Their assignment notes are the available source evidence for disjoint subjects; no subject-level roster export is present, so the roster assertion itself cannot be independently re-performed. Pooling beyond those six, or claiming statistical significance not represented in the evidence, is unsupported. For `_161`, the signed primary correction is source-declared; the secondary conflict remains decisive for a full guardrail comparison.

## 5. Gate-by-gate status

| Gate | Status | Evidence and remaining limit |
|---|---|---|
| Database inspection | **PASS** | Eight databases opened read-only; all table metadata was inspected with SQLite metadata and PRAGMAs. Controlled cross-database failure captured and corrected by separate read-only retrieval plus in-memory key joins. Historical original traceback itself is not preserved. |
| Solver certification | **BLOCKED** | The continuous affine Charnes-Cooper conditions are mathematically stated; one finite real request (`case_54`) was exactly enumerated and proven. The 500-request census includes 418 CPO cases without an explicit future-response function, incomplete source authorization for other objectives, and fixed-option/overlap cases needing exact discrete modeling. No general optimizer implementation or global optimality test exists. |
| Authoritative output precision | **BLOCKED** | No authoritative decimal scale/rounding mode exists for required rates, CPO, or continuous allocations. Do not publish required inexact numeric cells until clarified. |
| Full A/B evidence audit | **PASS, restricted** | All 14 groups, both arms, every linked delivery, assignment/design text, ad variant, exact matching reports, cutoff, statuses, calculations, and validity disposition are documented above. Only six are supported for pooling; the remaining eight must not produce a pooled winner. |

## 6. Exact remaining questions/evidence

1. **Solver authorization:** For the 418 `cost_per_outcome` requests without a stated response formula, may historical CPO be used only as a descriptive ranking, or is an authoritative future-response formula intended? Until answered, do not claim a globally optimized future allocation for those requests. Confirm which net-value/max-outcome requests may use fixed blocks or projections; keep only request-authorized formulas.
2. **Solver implementation proof:** Before any CPO path is enabled, provide a concrete globally certifying implementation and tests for positive denominator, zero-outcome exclusion, infeasibility, ties, shared scope caps, exact ad caps, unallocated budget, and source-defined discrete choices. Prove the method's conditions per model; a success status from a generic solver is not proof.
3. **Output precision:** Obtain an authoritative numeric precision/rounding rule for CPO, rates, and any continuous dollar allocations, including serialization requirements. Do not use the worked sample as a global rule.
4. **A/B source evidence:** The six proposed poolable groups rely on the assignment notes' explicit disjoint-roster statements; no subject-level roster keys are supplied. If implementation must independently validate actual disjointness rather than accept signed assignment metadata, obtain the roster reconciliation or an authoritative sign-off. Do not pool any of the eight groups whose specific blockers are listed.
5. **Snapshot semantics:** Apply only explicit per-record revision text (e.g. `outcome-report_5217`, signed replacement of `outcome-report_1354`). The conflicting `secondary-report_743`/`_2500` pair has no such rule and remains ambiguous. Do not generalize one source's revision language to other records.

## Scope and action record

This is a read-only source audit and documentation task. No application code, tests, dataset files, SQLite databases, CSVs, `.env`, or prior Phase 1/2 documents were changed. No 500-request pipeline or Phase 3 implementation was run. Temporary audit scripts were removed; `git diff --check` is required after the report and log append. No commit or push was made.
