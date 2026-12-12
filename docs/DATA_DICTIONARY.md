# Data Dictionary

## Source inventory

This repository contains 500 scored requests, 37 sample requests, 37 matching sample plans, 30 campaign briefs, 8 SQLite databases, and a media catalog.

## `dataset/marketing_requests.csv`

| Column | Observed type | Rows | Nulls | Meaning / use |
|---|---|---:|---:|---|
| `case_id` | string | 500 | 0 | Unique scored request identifier. |
| `campaign_id` | string | 500 | 0 | Logical campaign key, campaign_01 through campaign_30. |
| `question` | string | 500 | 0 | Natural-language decision constraints and request-specific instructions. |
| `as_of` | ISO date string | 500 | 0 | Evidence cutoff; date-only YYYY-MM-DD. Range is 2026-01-13 through 2026-12-20. |
| `decision_deadline` | ISO date string | 500 | 0 | Latest decision/test-result deadline. Range is 2026-01-17 through 2026-12-23. |
| `budget_usd` | integer (Pandas int64) | 500 | 0 | Remaining rollout budget. Range is 120 through 215. |
| `objective` | string | 500 | 0 | `cost_per_outcome` (418 rows), `net_value` (52), or `max_confirmed_outcomes` (30). |
| `success_event` | string | 500 | 0 | Qualifying outcome event name to match in `outcome_reports.event`. |
| `outcome_value_usd` | float | 36 | 464 | Signed contribution per qualifying unit for net-value requests. Observed values are 26 or 42; 22/25 variants also occur in questions. |
| `incentive_cost_usd` | float | 10 | 490 | Signed/explicit incentive or cost adjustment named by the request. Observed values are 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 1.25, 2.00, 3.00. |
| `secondary_metric` | string | 500 | 0 | Protected secondary metric name to match in `secondary_reports.metric`. |
| `secondary_operator` | string | 500 | 0 | `<=` or `>=` for the secondary limit. |
| `secondary_limit_pct` | integer | 500 | 0 | Percentage limit or floor. |

There are no duplicate `case_id` values. Campaign counts are 16 for most campaigns, with 18 or 20 rows for some campaigns.

## `dataset/sample_marketing_requests.csv`

The sample file has the same 13 columns and 37 rows. It is coverage data, not a replacement for or subset format of the scored file. Null counts match the optional numeric fields: 35 null `outcome_value_usd` and 37 null `incentive_cost_usd`.

## `dataset/sample_output.csv`

The sample plan has exactly the required 8 output columns and 37 rows, one per sample case. Case coverage is exact with no missing or extra IDs.

| Column | Shape |
|---|---|
| `case_id` | string |
| `allocations_json` | JSON array of objects |
| `unallocated_budget_usd` | numeric scalar |
| `decision_metrics_json` | JSON array of objects |
| `creative_recommendations_json` | JSON array of objects |
| `comparisons_json` | JSON array of objects |
| `evidence_refs_json` | JSON array of objects |
| `rationale` | plain string |

## `dataset/output.csv`

Blank 8-column submission template. It has no data rows.

## Campaign briefs

Each `campaign_briefs/<brand>.md` contains a campaign title and an explicit `Campaign ID`, audience/market description, primary success metric, qualifying outcome, brief budget/allowance, and decision deadline. The 30 IDs are campaign_01 through campaign_30.

## SQLite logical keys

The databases contain no declared foreign-key constraints. Relationships are logical:

- `case_scopes.case_id` identifies request scopes.
- `delivery_report.scope_id` identifies the scope and `delivery_report.ad_id` identifies the ad.
- `ads.ad_id` identifies ad copy/media and `ads.campaign_id` identifies the campaign.
- `outcome_reports.delivery_id`, `secondary_reports.delivery_id`, `ab_tests.delivery_id`, and `video_segment_metrics.delivery_id` join delivery records.
- `ad_limits.scope_id` and `ad_limits.ad_id` identify ad/scope-specific caps.
- `ab_tests.comparison_id` identifies both arms; `ab_tests.arm_id` identifies arm 01/02.

## Media

The media directory contains 39 brand folders and 88 files. The `ads.media_path` column has 81 distinct field values; six ad records store newline-separated paths, expanding to 88 distinct file references. All 88 references resolve to inventoried assets. The inventory includes both campaign assets and supplied peer assets (for example Anker, Best Buy, Dunkin, Ford, Lindt, Meesho, Square). Asset extensions are `.jpg` and `.mp4`.
