# Data Catalog

Generated from the current repository inputs by `python -m code.main catalog --write-reports`.

## Discovered sources

- Scored requests: 500 (500 unique IDs)
- Sample requests/output: 37 / 37 (IDs match: True)
- SQLite files detected by SQLite file signature: 8
- Database tables inspected: 8
- Campaign briefs: 30 files; 30 unique campaign-ID mappings
- Media assets: 88; catalog references: 88; missing references: 0

## CSV contracts

- Request columns: `case_id, campaign_id, question, as_of, decision_deadline, budget_usd, objective, success_event, outcome_value_usd, incentive_cost_usd, secondary_metric, secondary_operator, secondary_limit_pct`
- Sample output columns: `case_id, allocations_json, unallocated_budget_usd, decision_metrics_json, creative_recommendations_json, comparisons_json, evidence_refs_json, rationale`
- CSV fields are retained in `source_rows`; validated typed records are exposed separately.

## Read-only access

- SQLite files are discovered using their 16-byte SQLite header, not filename suffix alone.
- Connections use SQLite read-only URI mode; values are bound as parameters and identifiers are quoted.
- Table/column discovery is dynamic; logical link validation is explicit and does not rely on declared foreign keys.

## Database tables

### `dataset/ab_tests.sqlite`

- `ab_tests`: 210 rows; primary key `comparison_id, arm_id, delivery_id`
  - Columns: `comparison_id` TEXT NOT NULL, `arm_id` TEXT NOT NULL, `delivery_id` TEXT NOT NULL, `assignment_method` TEXT NOT NULL, `changed_element` TEXT NOT NULL, `held_fixed` TEXT NOT NULL, `reported_on` TEXT NOT NULL
  - Indexes: `sqlite_autoindex_ab_tests_1` (UNIQUE; comparison_id, arm_id, delivery_id)
  - Declared foreign keys: 0

### `dataset/ad_limits.sqlite`

- `ad_limits`: 792 rows; primary key `limit_id`
  - Columns: `limit_id` TEXT NOT NULL, `scope_id` TEXT NOT NULL, `ad_id` TEXT NOT NULL, `max_spend_usd` REAL, `remaining_capacity` INTEGER, `effective_on` TEXT NOT NULL, `reported_on` TEXT NOT NULL, `reason` TEXT NOT NULL
  - Indexes: `sqlite_autoindex_ad_limits_1` (UNIQUE; limit_id)
  - Declared foreign keys: 0

### `dataset/ads.sqlite`

- `ads`: 221 rows; primary key `ad_id`
  - Columns: `ad_id` TEXT NOT NULL, `campaign_id` TEXT NOT NULL, `ad_copy` TEXT, `cta` TEXT, `media_path` TEXT NOT NULL DEFAULT '', `ad_source` TEXT NOT NULL, `brand` TEXT NOT NULL
  - Indexes: `sqlite_autoindex_ads_2` (UNIQUE; campaign_id, ad_id); `sqlite_autoindex_ads_1` (UNIQUE; ad_id)
  - Declared foreign keys: 0

### `dataset/case_scopes.sqlite`

- `case_scopes`: 1239 rows; primary key `scope_id`
  - Columns: `scope_id` TEXT NOT NULL, `case_id` TEXT, `country` TEXT NOT NULL, `region` TEXT, `audience` TEXT NOT NULL, `platform` TEXT NOT NULL, `channel` TEXT NOT NULL, `device` TEXT, `os` TEXT, `language` TEXT, `age_band` TEXT, `eligible` INTEGER, `max_spend_usd` REAL
  - Indexes: `sqlite_autoindex_case_scopes_1` (UNIQUE; scope_id)
  - Declared foreign keys: 0

### `dataset/delivery_report.sqlite`

- `delivery_report`: 2155 rows; primary key `delivery_id`
  - Columns: `delivery_id` TEXT NOT NULL, `scope_id` TEXT NOT NULL, `delivery_date` TEXT NOT NULL, `impressions` INTEGER NOT NULL, `clicks` INTEGER NOT NULL, `interactions` INTEGER, `video_starts` INTEGER, `spend_usd` REAL NOT NULL, `ad_id` TEXT NOT NULL
  - Indexes: `sqlite_autoindex_delivery_report_1` (UNIQUE; delivery_id)
  - Declared foreign keys: 0

### `dataset/outcome_reports.sqlite`

- `outcome_reports`: 4571 rows; primary key `report_id`
  - Columns: `report_id` TEXT NOT NULL, `delivery_id` TEXT NOT NULL, `event` TEXT NOT NULL, `stage` TEXT NOT NULL, `count` INTEGER, `reported_on` TEXT NOT NULL, `settles_on` TEXT, `measurement_definition` TEXT
  - Indexes: `sqlite_autoindex_outcome_reports_2` (UNIQUE; delivery_id, event, reported_on); `sqlite_autoindex_outcome_reports_1` (UNIQUE; report_id)
  - Declared foreign keys: 0

### `dataset/secondary_reports.sqlite`

- `secondary_reports`: 2193 rows; primary key `report_id`
  - Columns: `report_id` TEXT NOT NULL, `delivery_id` TEXT NOT NULL, `metric` TEXT NOT NULL, `numerator` INTEGER, `denominator` INTEGER, `window_days` INTEGER NOT NULL, `reported_on` TEXT NOT NULL, `settles_on` TEXT
  - Indexes: `sqlite_autoindex_secondary_reports_2` (UNIQUE; delivery_id, metric, reported_on); `sqlite_autoindex_secondary_reports_1` (UNIQUE; report_id)
  - Declared foreign keys: 0

### `dataset/video_segment_metrics.sqlite`

- `video_segment_metrics`: 594 rows; primary key `segment_report_id`
  - Columns: `segment_report_id` TEXT NOT NULL, `delivery_id` TEXT NOT NULL, `segment_start_ms` INTEGER NOT NULL, `segment_end_ms` INTEGER NOT NULL, `playbacks_at_start` INTEGER NOT NULL, `playbacks_at_end` INTEGER NOT NULL, `cta_clicks` INTEGER, `reported_on` TEXT NOT NULL
  - Indexes: `sqlite_autoindex_video_segment_metrics_1` (UNIQUE; segment_report_id)
  - Declared foreign keys: 0

## Logical relationship checks

- `case_scopes.case_id -> request case_id`: 537 distinct non-null source IDs; 537 matched; 0 unmatched; 45 null rows.
- `delivery_report.sqlite:delivery_report.scope_id` -> `case_scopes.sqlite:case_scopes.scope_id`: 1236 distinct source IDs; 0 unmatched
- `delivery_report.sqlite:delivery_report.ad_id` -> `ads.sqlite:ads.ad_id`: 221 distinct source IDs; 0 unmatched
- `outcome_reports.sqlite:outcome_reports.delivery_id` -> `delivery_report.sqlite:delivery_report.delivery_id`: 2155 distinct source IDs; 0 unmatched
- `secondary_reports.sqlite:secondary_reports.delivery_id` -> `delivery_report.sqlite:delivery_report.delivery_id`: 2096 distinct source IDs; 0 unmatched
- `ab_tests.sqlite:ab_tests.delivery_id` -> `delivery_report.sqlite:delivery_report.delivery_id`: 210 distinct source IDs; 0 unmatched
- `video_segment_metrics.sqlite:video_segment_metrics.delivery_id` -> `delivery_report.sqlite:delivery_report.delivery_id`: 270 distinct source IDs; 0 unmatched
- `ad_limits.sqlite:ad_limits.scope_id` -> `case_scopes.sqlite:case_scopes.scope_id`: 324 distinct source IDs; 0 unmatched
- `ad_limits.sqlite:ad_limits.ad_id` -> `ads.sqlite:ads.ad_id`: 94 distinct source IDs; 0 unmatched
- `request campaign_id -> brief Campaign ID`: 30 distinct IDs; 30 matched; 0 unmatched.
- `ad campaign_id -> brief Campaign ID`: 30 distinct IDs; 30 matched; 0 unmatched.

## Campaign briefs and media

- `campaign_01` -> `dataset/campaign_briefs/ikea.md`
- `campaign_02` -> `dataset/campaign_briefs/target.md`
- `campaign_03` -> `dataset/campaign_briefs/starbucks.md`
- `campaign_04` -> `dataset/campaign_briefs/cadbury.md`
- `campaign_05` -> `dataset/campaign_briefs/postman.md`
- `campaign_06` -> `dataset/campaign_briefs/att.md`
- `campaign_07` -> `dataset/campaign_briefs/dailyobjects.md`
- `campaign_08` -> `dataset/campaign_briefs/apple.md`
- `campaign_09` -> `dataset/campaign_briefs/samsung.md`
- `campaign_10` -> `dataset/campaign_briefs/nvidia.md`
- `campaign_11` -> `dataset/campaign_briefs/barnes-and-noble.md`
- `campaign_12` -> `dataset/campaign_briefs/ramp.md`
- `campaign_13` -> `dataset/campaign_briefs/fanout.md`
- `campaign_14` -> `dataset/campaign_briefs/draftkings.md`
- `campaign_15` -> `dataset/campaign_briefs/red-bull.md`
- `campaign_16` -> `dataset/campaign_briefs/amul.md`
- `campaign_17` -> `dataset/campaign_briefs/renault.md`
- `campaign_18` -> `dataset/campaign_briefs/amazon.md`
- `campaign_19` -> `dataset/campaign_briefs/flipkart.md`
- `campaign_20` -> `dataset/campaign_briefs/nike.md`
- `campaign_21` -> `dataset/campaign_briefs/puma.md`
- `campaign_22` -> `dataset/campaign_briefs/chagee.md`
- `campaign_23` -> `dataset/campaign_briefs/stripe.md`
- `campaign_24` -> `dataset/campaign_briefs/lovable.md`
- `campaign_25` -> `dataset/campaign_briefs/jbl.md`
- `campaign_26` -> `dataset/campaign_briefs/bose.md`
- `campaign_27` -> `dataset/campaign_briefs/hersheys.md`
- `campaign_28` -> `dataset/campaign_briefs/linkedin.md`
- `campaign_29` -> `dataset/campaign_briefs/cursor.md`
- `campaign_30` -> `dataset/campaign_briefs/github.md`

Media inventory paths are relative to `dataset/`; 0 files are not referenced in the ad catalog.
Media file types: `.jpg` 60, `.mp4` 28; classified as image 60, video 28. Total size: 23412768 bytes.
