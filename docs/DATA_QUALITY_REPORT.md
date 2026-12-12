# Data Quality Report

Generated from the current repository inputs by `python -m code.main catalog --write-reports`.

## CSV validation

- Scored request rows: 500; unique IDs: 500.
- Sample request rows: 37.
- Sample output rows: 37.
- Sample case ID sets match: True.
- Required headers, CSV row widths, IDs, numeric/date fields, and sample JSON array/object shapes are validated.

### Blank CSV fields by file

#### `marketing_requests.csv` (500 rows)

| Column | Validated type | Blank values |
|---|---|---:|
| `case_id` | `<class 'str'>` | 0 |
| `campaign_id` | `<class 'str'>` | 0 |
| `question` | `<class 'str'>` | 0 |
| `as_of` | `<class 'datetime.date'>` | 0 |
| `decision_deadline` | `<class 'datetime.date'>` | 0 |
| `budget_usd` | `<class 'decimal.Decimal'>` | 0 |
| `objective` | `<class 'str'>` | 0 |
| `success_event` | `<class 'str'>` | 0 |
| `outcome_value_usd` | `decimal.Decimal | None` | 464 |
| `incentive_cost_usd` | `decimal.Decimal | None` | 490 |
| `secondary_metric` | `<class 'str'>` | 0 |
| `secondary_operator` | `<class 'str'>` | 0 |
| `secondary_limit_pct` | `<class 'decimal.Decimal'>` | 0 |

#### `sample_marketing_requests.csv` (37 rows)

| Column | Validated type | Blank values |
|---|---|---:|
| `case_id` | `<class 'str'>` | 0 |
| `campaign_id` | `<class 'str'>` | 0 |
| `question` | `<class 'str'>` | 0 |
| `as_of` | `<class 'datetime.date'>` | 0 |
| `decision_deadline` | `<class 'datetime.date'>` | 0 |
| `budget_usd` | `<class 'decimal.Decimal'>` | 0 |
| `objective` | `<class 'str'>` | 0 |
| `success_event` | `<class 'str'>` | 0 |
| `outcome_value_usd` | `decimal.Decimal | None` | 35 |
| `incentive_cost_usd` | `decimal.Decimal | None` | 37 |
| `secondary_metric` | `<class 'str'>` | 0 |
| `secondary_operator` | `<class 'str'>` | 0 |
| `secondary_limit_pct` | `<class 'decimal.Decimal'>` | 0 |

#### `sample_output.csv` (37 rows)

| Column | Validated type | Blank values |
|---|---|---:|
| `case_id` | `<class 'str'>` | 0 |
| `allocations_json` | `list[dict[str, Any]]` | 0 |
| `unallocated_budget_usd` | `<class 'decimal.Decimal'>` | 0 |
| `decision_metrics_json` | `list[dict[str, Any]]` | 0 |
| `creative_recommendations_json` | `list[dict[str, Any]]` | 0 |
| `comparisons_json` | `list[dict[str, Any]]` | 0 |
| `evidence_refs_json` | `list[dict[str, Any]]` | 0 |
| `rationale` | `<class 'str'>` | 0 |

## SQLite quality and nulls

- Databases detected: 8; metadata inspections succeeded: 8.
- Declared foreign keys: 0

### `ab_tests.sqlite`

- `ab_tests`: 210 rows; null counts: none.

### `ad_limits.sqlite`

- `ad_limits`: 792 rows; null counts: `remaining_capacity` 774.

### `ads.sqlite`

- `ads`: 221 rows; null counts: `ad_copy` 3, `cta` 18.

### `case_scopes.sqlite`

- `case_scopes`: 1239 rows; null counts: `case_id` 45, `language` 2, `eligible` 45, `max_spend_usd` 593.

### `delivery_report.sqlite`

- `delivery_report`: 2155 rows; null counts: `video_starts` 1252.

### `outcome_reports.sqlite`

- `outcome_reports`: 4571 rows; null counts: `count` 62, `settles_on` 4509, `measurement_definition` 4049.

### `secondary_reports.sqlite`

- `secondary_reports`: 2193 rows; null counts: `numerator` 77, `settles_on` 2116.

### `video_segment_metrics.sqlite`

- `video_segment_metrics`: 594 rows; null counts: none.

## Logical IDs

Links are checked by explicit source/target identifiers. Null source IDs are omitted from unmatched-ID counts.

- `case_scopes.case_id -> request case_id`: PASS — 537 distinct non-null IDs; 537 matched; 0 unmatched; 45 null rows.
- `delivery_report.sqlite.delivery_report.scope_id` -> `case_scopes.sqlite.case_scopes.scope_id`: PASS — 1236 distinct IDs matched.
- `delivery_report.sqlite.delivery_report.ad_id` -> `ads.sqlite.ads.ad_id`: PASS — 221 distinct IDs matched.
- `outcome_reports.sqlite.outcome_reports.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id`: PASS — 2155 distinct IDs matched.
- `secondary_reports.sqlite.secondary_reports.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id`: PASS — 2096 distinct IDs matched.
- `ab_tests.sqlite.ab_tests.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id`: PASS — 210 distinct IDs matched.
- `video_segment_metrics.sqlite.video_segment_metrics.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id`: PASS — 270 distinct IDs matched.
- `ad_limits.sqlite.ad_limits.scope_id` -> `case_scopes.sqlite.case_scopes.scope_id`: PASS — 324 distinct IDs matched.
- `ad_limits.sqlite.ad_limits.ad_id` -> `ads.sqlite.ads.ad_id`: PASS — 94 distinct IDs matched.
- `request campaign_id -> brief Campaign ID`: PASS — 30 distinct IDs; 30 matched; 0 unmatched.
- `ad campaign_id -> brief Campaign ID`: PASS — 30 distinct IDs; 30 matched; 0 unmatched.

## Campaign briefs and media

- Brief mappings: 30 unique; unmatched/malformed brief warnings: 0.
- Media files inventoried: 88; missing catalog references: 0; unreferenced assets: 0.

## Warnings

- None.
