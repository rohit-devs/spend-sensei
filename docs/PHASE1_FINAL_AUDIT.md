# Phase 1 Final Audit

## Review result

**APPROVE PHASE 2**, with the evidence-citation acceptance condition below. Phase 1 can discover and read the supplied data without changing it, the input relationships have no orphan IDs in the audited joins, and the existing tests pass. Phase 2 must cite the actual delivery and outcome records supporting each metric; the worked `case_01` output omits several such references.

This is an independent audit of the current Phase 1 modules, repository instructions and output contract, all four CSVs, all eight SQLite files, and the relevant `case_01` records. The audit deliverables are this report, `PHASE1_RELATIONSHIP_MAP.md`, and the current-turn transcript entry in root `log.txt`. The required pytest suite calls `DataCatalog.write_reports()` and regenerated the existing `DATA_CATALOG.md` and `DATA_QUALITY_REPORT.md`; both were verified to equal a fresh render of current source data. No code, dataset, database, brief, media, `.env`, or submission artifact was edited. `.env` exists and is ignored; its contents were not read.

## Source inventory and validation

- `dataset/marketing_requests.csv`: 500 rows, 500 unique nonempty `case_id`s.
- `dataset/sample_marketing_requests.csv`: 37 rows, 37 unique nonempty IDs.
- `dataset/sample_output.csv`: 37 rows, 37 unique nonempty IDs; exactly matches the sample-request ID set.
- `dataset/output.csv`: header-only submission template, zero data rows.
- Together the scored and sample request files contain 537 distinct IDs, with no overlap.
- Eight SQLite database files were discovered by SQLite file signature. Each contains one table, and all eight opened read-only for inspection.
- Thirty campaign briefs map uniquely to the 30 campaign IDs; all 88 distinct ad media references resolve to the 88 inventoried files.
- No SQLite table declares a foreign key. Inferred key matches and cardinalities are detailed in [PHASE1_RELATIONSHIP_MAP.md](./PHASE1_RELATIONSHIP_MAP.md).

## SQLite schemas

In the tables below, `PK position` is the ordinal position in the primary key (`—` means not part of it); `NULL rows` is the exact observed SQL NULL count. `Default —` means SQLite reports no default. All table names, column order, declarations, defaults, keys, indexes, and counts below were read directly with `sqlite3` and `PRAGMA`.

### `dataset/ab_tests.sqlite`

Table `ab_tests`, **210 rows**. Primary key: `(comparison_id, arm_id, delivery_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `comparison_id` | TEXT | yes | — | 1 | 0 |
| `arm_id` | TEXT | yes | — | 2 | 0 |
| `delivery_id` | TEXT | yes | — | 3 | 0 |
| `assignment_method` | TEXT | yes | — | — | 0 |
| `changed_element` | TEXT | yes | — | — | 0 |
| `held_fixed` | TEXT | yes | — | — | 0 |
| `reported_on` | TEXT | yes | — | — | 0 |

Indexes: `sqlite_autoindex_ab_tests_1`, UNIQUE, columns `(comparison_id, arm_id, delivery_id)`, origin `pk`, not partial.

### `dataset/ad_limits.sqlite`

Table `ad_limits`, **792 rows**. Primary key: `(limit_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `limit_id` | TEXT | yes | — | 1 | 0 |
| `scope_id` | TEXT | yes | — | — | 0 |
| `ad_id` | TEXT | yes | — | — | 0 |
| `max_spend_usd` | REAL | no | — | — | 0 |
| `remaining_capacity` | INTEGER | no | — | — | 774 |
| `effective_on` | TEXT | yes | — | — | 0 |
| `reported_on` | TEXT | yes | — | — | 0 |
| `reason` | TEXT | yes | — | — | 0 |

Indexes: `sqlite_autoindex_ad_limits_1`, UNIQUE, columns `(limit_id)`, origin `pk`, not partial.

### `dataset/ads.sqlite`

Table `ads`, **221 rows**. Primary key: `(ad_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `ad_id` | TEXT | yes | — | 1 | 0 |
| `campaign_id` | TEXT | yes | — | — | 0 |
| `ad_copy` | TEXT | no | — | — | 3 |
| `cta` | TEXT | no | — | — | 18 |
| `media_path` | TEXT | yes | `''` | — | 0 |
| `ad_source` | TEXT | yes | — | — | 0 |
| `brand` | TEXT | yes | — | — | 0 |

Indexes: `sqlite_autoindex_ads_1`, UNIQUE, columns `(ad_id)`, origin `pk`, not partial; `sqlite_autoindex_ads_2`, UNIQUE, columns `(campaign_id, ad_id)`, origin `u`, not partial.

### `dataset/case_scopes.sqlite`

Table `case_scopes`, **1,239 rows**. Primary key: `(scope_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `scope_id` | TEXT | yes | — | 1 | 0 |
| `case_id` | TEXT | no | — | — | 45 |
| `country` | TEXT | yes | — | — | 0 |
| `region` | TEXT | no | — | — | 0 |
| `audience` | TEXT | yes | — | — | 0 |
| `platform` | TEXT | yes | — | — | 0 |
| `channel` | TEXT | yes | — | — | 0 |
| `device` | TEXT | no | — | — | 0 |
| `os` | TEXT | no | — | — | 0 |
| `language` | TEXT | no | — | — | 2 |
| `age_band` | TEXT | no | — | — | 0 |
| `eligible` | INTEGER | no | — | — | 45 |
| `max_spend_usd` | REAL | no | — | — | 593 |

Indexes: `sqlite_autoindex_case_scopes_1`, UNIQUE, columns `(scope_id)`, origin `pk`, not partial.

### `dataset/delivery_report.sqlite`

Table `delivery_report`, **2,155 rows**. Primary key: `(delivery_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `delivery_id` | TEXT | yes | — | 1 | 0 |
| `scope_id` | TEXT | yes | — | — | 0 |
| `delivery_date` | TEXT | yes | — | — | 0 |
| `impressions` | INTEGER | yes | — | — | 0 |
| `clicks` | INTEGER | yes | — | — | 0 |
| `interactions` | INTEGER | no | — | — | 0 |
| `video_starts` | INTEGER | no | — | — | 1,252 |
| `spend_usd` | REAL | yes | — | — | 0 |
| `ad_id` | TEXT | yes | — | — | 0 |

Indexes: `sqlite_autoindex_delivery_report_1`, UNIQUE, columns `(delivery_id)`, origin `pk`, not partial.

### `dataset/outcome_reports.sqlite`

Table `outcome_reports`, **4,571 rows**. Primary key: `(report_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `report_id` | TEXT | yes | — | 1 | 0 |
| `delivery_id` | TEXT | yes | — | — | 0 |
| `event` | TEXT | yes | — | — | 0 |
| `stage` | TEXT | yes | — | — | 0 |
| `count` | INTEGER | no | — | — | 62 |
| `reported_on` | TEXT | yes | — | — | 0 |
| `settles_on` | TEXT | no | — | — | 4,509 |
| `measurement_definition` | TEXT | no | — | — | 4,049 |

Indexes: `sqlite_autoindex_outcome_reports_1`, UNIQUE, columns `(report_id)`, origin `pk`, not partial; `sqlite_autoindex_outcome_reports_2`, UNIQUE, columns `(delivery_id, event, reported_on)`, origin `u`, not partial.

### `dataset/secondary_reports.sqlite`

Table `secondary_reports`, **2,193 rows**. Primary key: `(report_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `report_id` | TEXT | yes | — | 1 | 0 |
| `delivery_id` | TEXT | yes | — | — | 0 |
| `metric` | TEXT | yes | — | — | 0 |
| `numerator` | INTEGER | no | — | — | 77 |
| `denominator` | INTEGER | no | — | — | 0 |
| `window_days` | INTEGER | yes | — | — | 0 |
| `reported_on` | TEXT | yes | — | — | 0 |
| `settles_on` | TEXT | no | — | — | 2,116 |

Indexes: `sqlite_autoindex_secondary_reports_1`, UNIQUE, columns `(report_id)`, origin `pk`, not partial; `sqlite_autoindex_secondary_reports_2`, UNIQUE, columns `(delivery_id, metric, reported_on)`, origin `u`, not partial.

### `dataset/video_segment_metrics.sqlite`

Table `video_segment_metrics`, **594 rows**. Primary key: `(segment_report_id)`. Declared foreign keys: none.

| Column | Declared type | NOT NULL | Default | PK position | NULL rows |
|---|---|---:|---|---:|---:|
| `segment_report_id` | TEXT | yes | — | 1 | 0 |
| `delivery_id` | TEXT | yes | — | — | 0 |
| `segment_start_ms` | INTEGER | yes | — | — | 0 |
| `segment_end_ms` | INTEGER | yes | — | — | 0 |
| `playbacks_at_start` | INTEGER | yes | — | — | 0 |
| `playbacks_at_end` | INTEGER | yes | — | — | 0 |
| `cta_clicks` | INTEGER | no | — | — | 0 |
| `reported_on` | TEXT | yes | — | — | 0 |

Indexes: `sqlite_autoindex_video_segment_metrics_1`, UNIQUE, columns `(segment_report_id)`, origin `pk`, not partial.

## CSV headers, observed types, nulls, and identifiers

Observed types below are Pandas `read_csv` inferences from the actual file values. Dates remain strings under that inference (the request Pydantic loader separately validates them as dates). Empty optional numeric cells infer as floating point where applicable. `nulls` are Pandas NA counts; a zero-row template has no meaningful value-level null count.

### Request files (both have this exact header and order)

`case_id,campaign_id,question,as_of,decision_deadline,budget_usd,objective,success_event,outcome_value_usd,incentive_cost_usd,secondary_metric,secondary_operator,secondary_limit_pct`

| Column | Scored dtype | Scored nulls / 500 | Sample dtype | Sample nulls / 37 |
|---|---|---:|---|---:|
| `case_id` | str | 0 | str | 0 |
| `campaign_id` | str | 0 | str | 0 |
| `question` | str | 0 | str | 0 |
| `as_of` | str (ISO date values) | 0 | str (ISO date values) | 0 |
| `decision_deadline` | str (ISO date values) | 0 | str (ISO date values) | 0 |
| `budget_usd` | int64 | 0 | float64 | 0 |
| `objective` | str | 0 | str | 0 |
| `success_event` | str | 0 | str | 0 |
| `outcome_value_usd` | float64 | 464 | float64 | 35 |
| `incentive_cost_usd` | float64 | 490 | float64 | 37 |
| `secondary_metric` | str | 0 | str | 0 |
| `secondary_operator` | str | 0 | str | 0 |
| `secondary_limit_pct` | int64 | 0 | float64 | 0 |

`marketing_requests.csv`: 500 records; `case_id` missing 0, duplicate occurrences beyond first 0, distinct IDs 500. Complete representative record (`case_36`):

```json
{
  "case_id": "case_36",
  "campaign_id": "campaign_02",
  "question": "We can run one more $125 block for Target. This request is to maximize the contribution from retained eligible units while preserving our service limit. Which product should lead? Calculate value using the signed contribution per qualifying unit for each product. The signed contribution terms published and effective on 2026-12-15 are $22 per qualifying unit for ad_09 and $25 for ad_11. These amounts already reflect returns and offer credits. Count individual featured Apple units that were paid for and fulfilled, with canceled or returned units deducted.",
  "as_of": "2026-12-16",
  "decision_deadline": "2026-12-19",
  "budget_usd": "125",
  "objective": "net_value",
  "success_event": "net_fulfilled_featured_apple_unit",
  "outcome_value_usd": "",
  "incentive_cost_usd": "",
  "secondary_metric": "late_gift_fulfillment_rate",
  "secondary_operator": "<=",
  "secondary_limit_pct": "6"
}
```

`sample_marketing_requests.csv`: 37 records; `case_id` missing 0, duplicate occurrences beyond first 0, distinct IDs 37. Its complete representative row is the `case_01` request below.

### Output files (both have this exact header and order)

`case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale`

| Column | `sample_output.csv` inferred dtype | Nulls / 37 | `dataset/output.csv` inferred dtype | Nulls |
|---|---|---:|---|---|
| `case_id` | str | 0 | object (zero rows) | N/A |
| `allocations_json` | str, serialized JSON | 0 | object (zero rows) | N/A |
| `unallocated_budget_usd` | int64 | 0 | object (zero rows) | N/A |
| `decision_metrics_json` | str, serialized JSON | 0 | object (zero rows) | N/A |
| `creative_recommendations_json` | str, serialized JSON | 0 | object (zero rows) | N/A |
| `comparisons_json` | str, serialized JSON | 0 | object (zero rows) | N/A |
| `evidence_refs_json` | str, serialized JSON | 0 | object (zero rows) | N/A |
| `rationale` | str | 0 | object (zero rows) | N/A |

`sample_output.csv`: 37 records; `case_id` missing 0, duplicate occurrences beyond first 0, distinct IDs 37. Its complete representative row is reproduced under `case_01` below. `dataset/output.csv` is confirmed to be a **blank, header-only template**, not a generated prediction file: zero records and no representative row or inferable value-level null counts.

## JSON output contract

Verified against `dataset/output_json.md`, `problem_statement.md`, and `SUBMISSION.md`:

- The CSV has eight columns in the exact order above. Each `_json` cell is a JSON **array of objects**; an empty list is `[]`.
- Use JSON `null` when a value cannot be reported (including pending/undefined values); use numeric `0` only for a measured zero. The submission guide also requires pending counts to remain `null` and confirmed zero counts to remain numeric `0`.
- Metric statuses: `confirmed` = settled by cutoff; `pending` = result still expected; `unavailable` = no usable value at cutoff; `partial_window` = only part of the window is measured; `projected` = forecast.
- A decision metric object identifies `ad_variant_id`, `scope.scope_id`, `primary`, and `secondary`. Each metric has `name`, `value`, `unit`, and `status`; the secondary also has `operator`, `limit`, and `meets_limit` (`true`, `false`, or `null`).
- An allocation object has `ad_variant_id`, `scope.scope_id`, and `allocation_usd`.
- A creative recommendation identifies the variant (or `null` for a new idea), `element`, and `proposed_change`; use `reference` for a relevant timestamp/detail and cite its source in `evidence_refs_json`.
- A comparison lists `arms`, `varied`, and `held_fixed`. Completed comparisons use `status: "analyzed"` with a real comparison ID and a finding; proposed comparisons use `status: "proposed"`, `comparison_id: null`, short arm names, and a decision rule. When supplied test prices/deadlines affect feasibility, include the corresponding estimate and fit fields.
- An evidence reference uses `source_id` plus `detail`; rationale is a brief plain-text explanation.

The current `SampleOutputRecord` model validates that each JSON field parses to a list of dictionaries. It does **not** validate the nested object schemas, status vocabulary, null/zero semantics, IDs, numeric units, or cross-field budget/evidence consistency. Those checks must be implemented and tested before output generation.

## Complete `case_01` reconstruction

### Request row

The complete source row from `dataset/sample_marketing_requests.csv` is:

```json
{
  "case_id": "case_01",
  "campaign_id": "campaign_03",
  "question": "Boston's cheaper Starbucks video is on the booking list and Seattle has a video and a text ad under review. Divide the $180 using the completed Boston comparison and the Seattle reports visible at cutoff. Explain why the pending Seattle text result cannot change today's booking, then propose a single opening-shot test with a timestamp. Count one first paid app order per new customer after an ad-attributed install, once a participating store fulfills it.",
  "as_of": "2026-06-05",
  "decision_deadline": "2026-06-07",
  "budget_usd": "180.0",
  "objective": "cost_per_outcome",
  "success_event": "first_fulfilled_attributed_app_order",
  "outcome_value_usd": "",
  "incentive_cost_usd": "",
  "secondary_metric": "seven_day_uninstall_rate",
  "secondary_operator": "<=",
  "secondary_limit_pct": "10.0"
}
```

The mapped brief is `campaign_03` in `dataset/campaign_briefs/starbucks.md`. It defines cost per first fulfilled in-app order from an attributed new install and asks that the relevant attribution/fulfillment windows be settled. The request asks for a cost-per-outcome decision, protects seven-day uninstall rate at `<= 10%`, and sets a June 5 evidence cutoff and June 7 deadline.

### Exact complete sample output row

The following is the complete `case_01` row from `dataset/sample_output.csv`. JSON-valued cells are shown as their exact serialized CSV cell strings:

```json
{
  "case_id": "case_01",
  "allocations_json": "[{\"ad_variant_id\":\"ad_12\",\"scope\":{\"scope_id\":\"scope_110\"},\"allocation_usd\":55},{\"ad_variant_id\":\"ad_13\",\"scope\":{\"scope_id\":\"scope_29\"},\"allocation_usd\":110}]",
  "unallocated_budget_usd": "15",
  "decision_metrics_json": "[{\"ad_variant_id\":\"ad_13\",\"scope\":{\"scope_id\":\"scope_110\"},\"primary\":{\"name\":\"cost_per_outcome\",\"value\":6.0,\"unit\":\"USD\",\"status\":\"confirmed\"},\"secondary\":{\"name\":\"seven_day_uninstall_rate\",\"value\":12.0,\"unit\":\"percent\",\"status\":\"confirmed\",\"operator\":\"<=\",\"limit\":10,\"meets_limit\":false}},{\"ad_variant_id\":\"ad_12\",\"scope\":{\"scope_id\":\"scope_110\"},\"primary\":{\"name\":\"cost_per_outcome\",\"value\":9.0,\"unit\":\"USD\",\"status\":\"confirmed\"},\"secondary\":{\"name\":\"seven_day_uninstall_rate\",\"value\":4.0,\"unit\":\"percent\",\"status\":\"confirmed\",\"operator\":\"<=\",\"limit\":10,\"meets_limit\":true}},{\"ad_variant_id\":\"ad_13\",\"scope\":{\"scope_id\":\"scope_29\"},\"primary\":{\"name\":\"cost_per_outcome\",\"value\":6.0,\"unit\":\"USD\",\"status\":\"confirmed\"},\"secondary\":{\"name\":\"seven_day_uninstall_rate\",\"value\":3.33,\"unit\":\"percent\",\"status\":\"confirmed\",\"operator\":\"<=\",\"limit\":10,\"meets_limit\":true}},{\"ad_variant_id\":\"ad_12\",\"scope\":{\"scope_id\":\"scope_29\"},\"primary\":{\"name\":\"cost_per_outcome\",\"value\":10.0,\"unit\":\"USD\",\"status\":\"confirmed\"},\"secondary\":{\"name\":\"seven_day_uninstall_rate\",\"value\":null,\"unit\":\"percent\",\"status\":\"pending\",\"operator\":\"<=\",\"limit\":10,\"meets_limit\":null}}]",
  "creative_recommendations_json": "[{\"ad_variant_id\":\"ad_13\",\"element\":\"video opening\",\"reference\":\"00:03–00:04\",\"proposed_change\":\"Open with the phone shot and the on-screen line “Order ahead in the app.”\",\"reason\":\"The phone shot gives viewers a clear next step. Test it up front and measure completed orders.\",\"source_id\":\"video-segment_02\"}]",
  "comparisons_json": "[{\"status\":\"analyzed\",\"comparison_id\":\"ab-test_01\",\"arms\":[\"arm_01\",\"arm_02\"],\"varied\":[\"video attached versus text only\"],\"held_fixed\":[\"copy\",\"CTA\",\"offer\",\"audience\",\"placement\",\"spend\"],\"finding\":\"Video was cheaper at $6 per fulfilled order, but 12% uninstalls missed the 10% limit. Text passed at 4% and cost $9 per order.\"},{\"status\":\"proposed\",\"comparison_id\":null,\"arms\":[\"current opening\",\"order ahead shown first\"],\"varied\":[\"opening scene\"],\"held_fixed\":[\"Seattle audience\",\"copy\",\"CTA\",\"offer\",\"placement\"],\"decision_rule\":\"Switch if the edit lowers cost per fulfilled first order and seven-day uninstalls stay at or below 10% after both arms settle.\"}]",
  "evidence_refs_json": "[{\"source_id\":\"case_01\",\"detail\":\"$180 remaining and 10% maximum uninstall rate\"},{\"source_id\":\"ab-test_01\",\"detail\":\"Boston video versus text comparison\"},{\"source_id\":\"outcome-report_02\",\"detail\":\"Video produced 12 qualifying Boston orders\"},{\"source_id\":\"secondary-report_01\",\"detail\":\"Boston video had 3 uninstalls from 25 reviewed installs\"},{\"source_id\":\"outcome-report_04\",\"detail\":\"Text produced 8 qualifying Boston orders\"},{\"source_id\":\"secondary-report_02\",\"detail\":\"Boston text had 1 uninstall from 25 reviewed installs\"},{\"source_id\":\"ad-limit_01\",\"detail\":\"Boston text is capped at $55\"},{\"source_id\":\"outcome-report_06\",\"detail\":\"Video produced 15 qualifying Seattle orders\"},{\"source_id\":\"secondary-report_03\",\"detail\":\"Seattle video had 1 uninstall from 30 reviewed installs\"},{\"source_id\":\"secondary-report_04\",\"detail\":\"Seattle text uninstall count was pending\"},{\"source_id\":\"scope_29\",\"detail\":\"Seattle allocation limit is $110\"},{\"source_id\":\"video-segment_02\",\"detail\":\"Phone shot and “Order ahead in the app” at 00:03–00:04\"},{\"source_id\":\"delivery_04\",\"detail\":\"ad_12 ran in Seattle on May 31. $90 spent, 7,430 impressions, 151 clicks.\"}]",
  "rationale": "Use Boston text. The video is cheaper per order but misses the uninstall limit. In Seattle, the text ad’s uninstall report arrives Jun 8, a day late for this decision. Keep the Seattle video and try the order-ahead phone shot as its opener."
}
```

### Every cited ID and its source record

All **13/13** `source_id` values in this row resolve. `case_01` resolves to the request CSV, not a SQLite record. Exact relevant record fields are reproduced below; `NULL` is the SQLite NULL value.

| Cited source ID | Actual source record |
|---|---|
| `case_01` | Request row reproduced above; $180 budget, 10% uninstall threshold, `as_of=2026-06-05`. |
| `ab-test_01` | `ab_tests.sqlite.ab_tests` has two complete records. `arm_01`, `delivery_01`: `assignment_method=Arm A drew its control group at random from “new eligible iPhone customers”. Starbucks ran this ad in Boston on 2026-05-26.` `changed_element=This is the Starbucks control in Boston. The caption opens with “On a tight break? Order in the Starbucks app and choose a pickup time at a participating store.” The button reads “Install Now”. Arm B contains the change. The attachment changed from video to text only.` `held_fixed=Both arms shared copy, CTA label, offer, audience, placement, delivery dates, and total arm spend. The Starbucks control ran on Facebook feed in Boston on 2026-05-26.` `reported_on=2026-06-03`. `arm_02`, `delivery_02`: `assignment_method=Arm B received a randomized share of “new eligible iPhone customers”. Starbucks ran this ad in Boston on 2026-05-26.` `changed_element=This is the Starbucks treatment in Boston. The caption opens with “On a tight break? Order in the Starbucks app and choose a pickup time at a participating store.” The button reads “Install Now”. Arm B contains the change. The attachment changed from video to text only.` `held_fixed=Both arms shared copy, CTA label, offer, audience, placement, delivery dates, and total arm spend. The Starbucks treatment ran on Facebook feed in Boston on 2026-05-26.` `reported_on=2026-06-03`. |
| `outcome-report_02` | `outcome_reports.sqlite.outcome_reports`: `{report_id: outcome-report_02, delivery_id: delivery_01, event: first_fulfilled_attributed_app_order, stage: outcome, count: 12, reported_on: 2026-05-29, settles_on: NULL, measurement_definition: NULL}` |
| `secondary-report_01` | `secondary_reports.sqlite.secondary_reports`: `{report_id: secondary-report_01, delivery_id: delivery_01, metric: seven_day_uninstall_rate, numerator: 3, denominator: 25, window_days: 7, reported_on: 2026-06-03, settles_on: NULL}` |
| `outcome-report_04` | `outcome_reports.sqlite.outcome_reports`: `{report_id: outcome-report_04, delivery_id: delivery_02, event: first_fulfilled_attributed_app_order, stage: outcome, count: 8, reported_on: 2026-05-29, settles_on: NULL, measurement_definition: NULL}` |
| `secondary-report_02` | `secondary_reports.sqlite.secondary_reports`: `{report_id: secondary-report_02, delivery_id: delivery_02, metric: seven_day_uninstall_rate, numerator: 1, denominator: 25, window_days: 7, reported_on: 2026-06-03, settles_on: NULL}` |
| `ad-limit_01` | `ad_limits.sqlite.ad_limits`: `{limit_id: ad-limit_01, scope_id: scope_110, ad_id: ad_12, max_spend_usd: 55.0, remaining_capacity: 12, effective_on: 2026-06-05, reported_on: 2026-06-05, reason: Boston operations cleared up to $55 of additional spend for this placement and variant.}` |
| `outcome-report_06` | `outcome_reports.sqlite.outcome_reports`: `{report_id: outcome-report_06, delivery_id: delivery_03, event: first_fulfilled_attributed_app_order, stage: outcome, count: 15, reported_on: 2026-05-30, settles_on: NULL, measurement_definition: NULL}` |
| `secondary-report_03` | `secondary_reports.sqlite.secondary_reports`: `{report_id: secondary-report_03, delivery_id: delivery_03, metric: seven_day_uninstall_rate, numerator: 1, denominator: 30, window_days: 7, reported_on: 2026-06-04, settles_on: NULL}` |
| `secondary-report_04` | `secondary_reports.sqlite.secondary_reports`: `{report_id: secondary-report_04, delivery_id: delivery_04, metric: seven_day_uninstall_rate, numerator: NULL, denominator: 28, window_days: 7, reported_on: 2026-06-05, settles_on: 2026-06-08}` |
| `scope_29` | `case_scopes.sqlite.case_scopes`: `{scope_id: scope_29, case_id: case_01, country: US, region: Seattle, audience: new eligible iPhone customers, platform: Facebook, channel: facebook_feed, device: mobile, os: iOS, language: NULL, age_band: 18+, eligible: 1, max_spend_usd: 110.0}` |
| `video-segment_02` | `video_segment_metrics.sqlite.video_segment_metrics`: `{segment_report_id: video-segment_02, delivery_id: delivery_03, segment_start_ms: 3000, segment_end_ms: 4000, playbacks_at_start: 690, playbacks_at_end: 580, cta_clicks: 36, reported_on: 2026-05-28}` |
| `delivery_04` | `delivery_report.sqlite.delivery_report`: `{delivery_id: delivery_04, scope_id: scope_29, delivery_date: 2026-05-31, impressions: 7430, clicks: 151, interactions: 184, video_starts: NULL, spend_usd: 90.0, ad_id: ad_12}` |

Additional joined records used to check eligibility and the media link:

- `scope_110`: `{scope_id: scope_110, case_id: case_01, country: US, region: Boston, audience: new eligible iPhone customers, platform: Facebook, channel: facebook_feed, device: mobile, os: iOS, language: NULL, age_band: 18+, eligible: 1, max_spend_usd: 70.0}`.
- `ads.sqlite.ads` for `ad_12`: campaign `campaign_03`, Starbucks, campaign ad; copy “On a tight break? Order in the Starbucks app and choose a pickup time at a participating store.”, CTA `Install Now`, empty media path.
- `ads.sqlite.ads` for `ad_13`: same campaign, brand, copy and CTA; media path `media/starbucks/scheduled-pickup-1094349916323568.mp4`.
- All four delivery rows: `delivery_01` = Boston/scope_110/ad_13, 2026-05-26, $72, 6,400 impressions, 168 clicks, 245 interactions, 1,040 video starts; `delivery_02` = Boston/scope_110/ad_12, same date, $72, 6,400 impressions, 132 clicks, 164 interactions, `video_starts=NULL`; `delivery_03` = Seattle/scope_29/ad_13, 2026-05-27, $90, 7,550 impressions, 193 clicks, 271 interactions, 1,180 video starts; `delivery_04` is reproduced above.
- The only case-specific ad-limit row for the four historical placements is `ad-limit_01` for Boston text. The Seattle placements have no matching ad-limit row in the queried data; their explicit scope cap is available.
- `outcome-report_08`, **not cited in the sample output**, is `{report_id: outcome-report_08, delivery_id: delivery_04, event: first_fulfilled_attributed_app_order, stage: outcome, count: 9, reported_on: 2026-06-03, settles_on: NULL, measurement_definition: NULL}`. `secondary-report_05` is a later record `{report_id: secondary-report_05, delivery_id: delivery_04, metric: seven_day_uninstall_rate, numerator: 0, denominator: 28, window_days: 7, reported_on: 2026-06-08, settles_on: NULL}` and is after the cutoff.

### Metrics, cutoff, and eligibility decisions

For `cost_per_outcome`, the request's exact success event is `first_fulfilled_attributed_app_order`. The data rule is historical delivery spend divided by the matching confirmed outcome count. For the secondary rate, it is `100 * numerator / denominator`.

| Placement | Spend / qualifying count | Primary calculation | Secondary calculation/status at cutoff | Scope and cap | June 5 decision |
|---|---:|---:|---|---|---|
| Boston video `ad_13` / `scope_110` | $72 / 12 | $72 / 12 = **$6.00/order** | 3 / 25 * 100 = **12%**, reported June 3, settled (null `settles_on`); limit `<=10%` fails | `eligible=1`, scope cap $70; no matching ad-limit row | Reject: confirmed secondary failure |
| Boston text `ad_12` / `scope_110` | $72 / 8 | $72 / 8 = **$9.00/order** | 1 / 25 * 100 = **4%**, reported June 3, settled; passes | `eligible=1`, scope cap $70; ad-specific max additional spend **$55**, effective/reported June 5 | Eligible; allocate up to $55 |
| Seattle video `ad_13` / `scope_29` | $90 / 15 | $90 / 15 = **$6.00/order** | 1 / 30 * 100 = **3.333…%**, reported June 4, settled; sample rounds to 3.33%; passes | `eligible=1`, scope cap **$110**; no matching ad-limit row | Eligible; allocate up to $110 |
| Seattle text `ad_12` / `scope_29` | $90 / 9 | $90 / 9 = **$10.00/order** | June 5 report has numerator `NULL`, denominator 28, settles June 8: **pending**, value `null`, `meets_limit=null` | `eligible=1`, scope cap $110; no matching ad-limit row | Do not allocate: cannot establish secondary pass by cutoff |

All cited primary outcome reports were published by `as_of`; all have non-null counts and `settles_on=NULL`. Under the repository's stated data rule, such records can be treated as settled. The future June 8 secondary row was correctly excluded. Important distinction: **Seattle text's primary outcome count is available (9); its secondary uninstall result is the pending result.**

Budget arithmetic: $180.00 request budget - $55 Boston text - $110 Seattle video = **$15 unallocated**. Allocations total $165 and do not exceed the Boston ad cap or either scope cap. The request gives no price for the proposed opening-shot test, so the sample does not include a test cost estimate.

### Creative source and timestamp

The ad catalog maps `ad_13` to `media/starbucks/scheduled-pickup-1094349916323568.mp4`. The cited segment record covers **3,000–4,000 ms** in the original video and was reported May 28, before `as_of`. The file was verified as present and 10.005 seconds long. Temporary frames sampled at 3.5 and 3.9 seconds visibly show a phone and the on-screen line **“Order ahead in the app”**; the temporary files were removed. The timestamp is within the original video's duration. Segment metrics record 690 playbacks at the start, 580 at the end, and 36 CTA clicks; these are engagement values, not proof of qualifying orders.

### What each output field says for this row

- `allocations_json`: $55 to Boston text (`ad_12`, `scope_110`) and $110 to Seattle video (`ad_13`, `scope_29`).
- `unallocated_budget_usd`: 15.
- `decision_metrics_json`: all four ad/scope candidate metrics, with confirmed primary CPO values; Boston video fails secondary, both Boston text and Seattle video pass, and Seattle text secondary is pending with null value/limit result.
- `creative_recommendations_json`: proposes making the verified 3–4 second phone shot the `ad_13` video opening.
- `comparisons_json`: reports the completed Boston video-versus-text comparison, then proposes a Seattle opening-scene test and its switch rule.
- `evidence_refs_json`: 13 cited IDs and brief claim descriptions, listed above.
- `rationale`: concise allocation rationale in plain text.

## Evidence-reference defect in the worked sample

The cited IDs are valid, but the sample's evidence list is **not complete for all material metric claims**:

1. The four CPOs depend on the spend in `delivery_01` through `delivery_04`; only `delivery_04` is cited. `ab-test_01` gives arm-to-delivery IDs/design, not spend values.
2. The Seattle text primary metric ($90 / 9 = $10) depends on `outcome-report_08`, which is not cited.
3. The Boston video and text, and Seattle video, primary counts have their outcome reports cited, but the corresponding delivery spend rows (`delivery_01`, `_02`, `_03`) are absent.
4. `scope_110` is absent as an evidence reference despite being used for Boston eligibility and its scope cap. `ad-limit_01` does identify the Boston text pair and $55 cap but does not replace the full scope record for other placements.

This is a **worked-sample citation omission**, not an orphan or corrupted source-data finding. Do not copy the sample's citation coverage as a standard. For Phase 2, attach the actual delivery and outcome IDs supporting each displayed primary metric and the scope/ad-limit IDs supporting each eligibility/cap decision; in particular, cite `outcome-report_08` for Seattle text's confirmed primary result while keeping `secondary-report_04` pending.

The relationship audit also found a source-document discrepancy: `docs/DATABASE_MAP.md` says an A/B comparison arm maps to one delivery. Actual data contains 98 comparisons with two arms each, and 14 arm groups span two delivery records. Phase 2 must aggregate a multi-delivery arm only when the evidence supports pooling; the documented single-delivery assumption is not a schema constraint. This audit records the discrepancy without changing the existing document.

## Phase 1 code and test review

The current Python 3.12.10 environment ran `.\.venv\Scripts\python.exe -m pytest`: **7 passed**. The project requirements file lists `pandas`, `numpy`, `pydantic`, `python-dotenv`, `openai`, `scipy`, and `pytest` without version pins. Current Phase 1 implementation uses Python's standard library for CSV/SQLite/filesystem work, Pydantic for record validation, and pytest for tests; it does not yet call Pandas, NumPy, OpenAI, or SciPy.

| Module | Actual responsibilities / public functions | Current limitations relevant to later phases |
|---|---|---|
| `code/main.py` | `build_parser()` defines `catalog`, `--root`, and `--write-reports`; `main()` builds `ProjectPaths`/`DataCatalog`, optionally writes the two catalog reports, prints summary JSON. | No full-run mode, request agent, output writer, evaluator, or `output.csv` generation. |
| `code/config.py` | `ProjectPaths.from_root()` and properties for dataset, three CSVs, briefs, media, and docs. | Paths are configurable by project root only; no model/API configuration. |
| `code/data/records.py` | `StrictRecord`, `MarketingRequest`, `SampleOutputRecord`; parses dates/Decimals, rejects extra fields, checks required text/operator, validates finite numeric values and JSON list-of-dict cells. | Output nested records remain `dict[str, Any]`; no strict nested schema or business-rule validation. |
| `code/data/csv_loader.py` | `CsvValidationError`, generic `CsvTable`, `CsvLoader.load_requests()`, `load_sample_output()`, `_read()`, `_ensure_unique_ids()`. Preserves source row strings and validates row width, headers, IDs, Pydantic values, and sample JSON parsing. | Header validation compares sets, so it accepts reordered columns; exact order is retained but not enforced. It rejects unexpected columns, does not use Pandas, and has no output writer. |
| `code/data/database.py` | Metadata dataclasses; `quote_identifier()`; `SQLiteCatalog` discovery, read-only connection, schema inspection, row fetch with quoted identifiers and bound values, and `validate_logical_links()`. | Logical-link validation counts distinct source IDs/unmatched values, not row matches, duplicate targets, join fan-out, cross-campaign membership, or temporal limit selection. |
| `code/data/brief_loader.py` | `CampaignBrief`, `BriefCatalog`, `load_briefs()`; maps unique explicit Campaign ID text from Markdown/plain text files. | Only `.md`/`.txt`; regex expects the observed inline backtick ID presentation; no PDF/docx/general brief parser. |
| `code/data/media_catalog.py` | `MediaAsset`, `MediaCatalog`, `build_media_catalog()`; recursively catalogs relative paths, extension, size, MIME-derived image/video type, expands newline-separated references, detects missing/escaping paths. | Does not inspect image/video content, duration, frame timestamps, or OCR/visual semantics. |
| `code/data/catalog.py` | `DataCatalog` loads CSVs, DB metadata, briefs and media; checks IDs/campaign mappings/eight logical links; getters; `summary()`, report renderers/writer, `source_file_hashes()`, `to_json()`. | It hardcodes the current known database/table names and logical-link declarations. It is an inventory/validation layer, not a case-specific evidence retriever or metric/decision engine. `source_file_hashes()` reads whole inputs into memory. |
| `code/__init__.py`, `code/data/__init__.py` | Package docstrings. | No additional functionality. |
| `code/evaluation/main.py`, `code/evaluation/evaluation.md`, `code/evaluation/usage_report.md` | Present but empty. | No evaluator, per-case verdicts, or token/cost report yet. |
| `tests/test_data_catalog.py` | Seven tests cover real CSV/sample counts and headers; invalid columns/duplicate IDs/malformed JSON; read-only DB access/query parameterization; signature discovery/quoted identifiers; logical links/brief IDs; media path resolution; warning/report generation. Dataset hashes are checked around read-only access. | No tests for Phase 2 metrics, cutoff/settlement logic, eligibility decisions, allocation/budget, exact output column ordering, nested JSON schema semantics, or evidence-reference completeness. |

The catalog's `render_data_quality_report()` writes `docs/DATA_CATALOG.md` and `docs/DATA_QUALITY_REPORT.md` when its report-writing path is invoked. They describe the current observed inventory. The current `.gitignore` excludes `.env`, `.venv`, `log.txt`, `agent-trace/`, `agent-trace.zip`, `chat_transcript.zip`, `code.zip`, and root `output.csv`.

## Log and trace audit

- Root `log.txt` exists, is ignored by Git, and contains a session-start entry dated `2026-12-12T22:59:17+05:30` plus dated development/verification entries.
- The initial session-start entry's `tool` and checkout path are present. Its model field remains the literal unavailable-context placeholder, and its branch field remains `<working branch not queried>`. Later entries observe `main`, but that does not prove which branch was checked at the initial timestamp. These historical values cannot safely be reconstructed; preserve and disclose them rather than inventing metadata.
- Earlier turns in the log include labeled summaries where the original prompt text was not retained. The current audit turn must be appended verbatim with the AGENTS.md four-section format; runtime model metadata is unavailable in this review context and must not be guessed.
- `agent-trace/` and `agent-trace.zip` are absent. No session export was created. Per `agent_trace_instructions.md`, finish/close the contributing coding sessions, collect only their genuine challenge-specific structured traces, inspect for secrets/private data, then create and verify `agent-trace.zip`. The outer `chat_transcript.zip` must contain `log.txt` and `agent-trace.zip` at its root.
- `code/evaluation/evaluation.md` and `usage_report.md` are empty and the root generated scored `output.csv` is absent. This is expected at Phase 1, but those items remain required before final packaging.

## Recommendation and Phase 2 acceptance condition

**APPROVE PHASE 2.** Phase 1's read-only ingestion/catalog foundation is verified: 500 scored IDs, exact 37-case sample pairing, all eight databases inspectable, all direct logical IDs match, all 30 campaign briefs map uniquely, all 88 media references resolve, and all 7 current tests pass.

Before accepting Phase 2 results, require the implementation to:

1. Treat the sample plan as an example, not a complete citation oracle.
2. Cite each actual delivery spend record and each qualifying outcome record used for every CPO; include `delivery_01`, `delivery_02`, `delivery_03`, and `outcome-report_08` where relevant to `case_01`.
3. Cite the scope and exact applicable time-filtered ad-limit records behind eligibility and caps.
4. Add focused tests for `as_of`/settlement boundaries, exact success-event denominators, missing/pending values, secondary-limit boundaries, budget conservation, and source-ID support.
5. Support A/B arms that contain multiple delivery records; test and cite all constituent delivery/report IDs when pooling is justified.

The missing trace export, historical log placeholders, evaluator reports, and generated scored output remain **submission-readiness work**, not changes made by this Phase 1 audit.
