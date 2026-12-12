# Database Map

None of the eight discovered SQLite files declares foreign keys. Each table has a primary-key unique index; these additional UNIQUE indexes are also declared:

- `ads`: (`campaign_id`, `ad_id`)
- `outcome_reports`: (`delivery_id`, `event`, `reported_on`)
- `secondary_reports`: (`delivery_id`, `metric`, `reported_on`)

Joins must be validated by ID existence and scope/campaign membership; a database index does not establish a logical relationship.

## `dataset/ads.sqlite` — `ads`

221 rows.

| Column | SQLite type | Key / null finding |
|---|---|---|
| `ad_id` | TEXT | Primary key; 221 unique values |
| `campaign_id` | TEXT | Campaign key; 30 distinct values |
| `ad_copy` | TEXT | 3 null |
| `cta` | TEXT | 18 null |
| `media_path` | TEXT | 81 distinct field values; six rows contain newline-separated paths that expand to 88 distinct file references |
| `ad_source` | TEXT | `campaign` or `peer` |
| `brand` | TEXT | 40 distinct brands |

Indexes: UNIQUE on (`ad_id`) as the primary key and UNIQUE on (`campaign_id`, `ad_id`); no foreign keys.

## `dataset/case_scopes.sqlite` — `case_scopes`

1239 rows.

| Column | SQLite type | Key / null finding |
|---|---|---|
| `scope_id` | TEXT | Primary key |
| `case_id` | TEXT | 45 null; maps request-specific scopes |
| `country` | TEXT | 20 distinct |
| `region` | TEXT | 63 distinct |
| `audience` | TEXT | 225 distinct |
| `platform` | TEXT | 6 distinct |
| `channel` | TEXT | 16 distinct |
| `device` | TEXT | 3 distinct |
| `os` | TEXT | 8 distinct |
| `language` | TEXT | 2 null |
| `age_band` | TEXT | 20 distinct |
| `eligible` | INTEGER | 45 null; 0/1 values where present |
| `max_spend_usd` | REAL | 593 null; scope-specific cap where present |

Primary key: `scope_id`. Index: UNIQUE on (`scope_id`). No foreign keys.

## `dataset/delivery_report.sqlite` — `delivery_report`

2155 rows.

| Column | SQLite type | Null / key finding |
|---|---|---|
| `delivery_id` | TEXT | Primary key |
| `scope_id` | TEXT | Logical join to case scope |
| `delivery_date` | TEXT | 344 distinct dates |
| `impressions` | INTEGER | No null |
| `clicks` | INTEGER | No null |
| `interactions` | INTEGER | No null |
| `video_starts` | INTEGER | 1252 null |
| `spend_usd` | REAL | No null |
| `ad_id` | TEXT | Logical join to ads |

Indexes: UNIQUE on (`delivery_id`) as the primary key. No foreign keys.

## `dataset/outcome_reports.sqlite` — `outcome_reports`

4571 rows.

| Column | SQLite type | Null / key finding |
|---|---|---|
| `report_id` | TEXT | Primary key |
| `delivery_id` | TEXT | Logical join to delivery |
| `event` | TEXT | 82 distinct event names |
| `stage` | TEXT | funnel/outcome stage |
| `count` | INTEGER | 62 null |
| `reported_on` | TEXT | Publication date |
| `settles_on` | TEXT | 4509 null; future settlement date where present |
| `measurement_definition` | TEXT | 4049 null |

Indexes: UNIQUE on (`report_id`) as the primary key and UNIQUE on (`delivery_id`, `event`, `reported_on`). No foreign keys.

## `dataset/secondary_reports.sqlite` — `secondary_reports`

2193 rows.

| Column | SQLite type | Null / key finding |
|---|---|---|
| `report_id` | TEXT | Primary key |
| `delivery_id` | TEXT | Logical join to delivery |
| `metric` | TEXT | 61 distinct metric names |
| `numerator` | INTEGER | 77 null |
| `denominator` | INTEGER | 0 null |
| `window_days` | INTEGER | 7 distinct windows |
| `reported_on` | TEXT | Publication date |
| `settles_on` | TEXT | 2116 null; future settlement date where present |

Indexes: UNIQUE on (`report_id`) as the primary key and UNIQUE on (`delivery_id`, `metric`, `reported_on`). No foreign keys.

## `dataset/ad_limits.sqlite` — `ad_limits`

792 rows.

| Column | SQLite type | Null / key finding |
|---|---|---|
| `limit_id` | TEXT | Primary key |
| `scope_id` | TEXT | Logical join to scope |
| `ad_id` | TEXT | Logical join to ad |
| `max_spend_usd` | REAL | Effective cap |
| `remaining_capacity` | INTEGER | 774 null |
| `effective_on` | TEXT | Effective date |
| `reported_on` | TEXT | Publication date |
| `reason` | TEXT | Constraint explanation |

Indexes: UNIQUE on (`limit_id`) as the primary key. No foreign keys.

## `dataset/ab_tests.sqlite` — `ab_tests`

210 rows.

Composite primary key: (`comparison_id`, `arm_id`, `delivery_id`); UNIQUE index on those same columns. The table maps a comparison arm to one delivery and stores assignment, changed element, held-fixed fields, and report date. No foreign keys.

## `dataset/video_segment_metrics.sqlite` — `video_segment_metrics`

594 rows.

| Column | SQLite type | Key / null finding |
|---|---|---|
| `segment_report_id` | TEXT | Primary key |
| `delivery_id` | TEXT | Logical join to delivery |
| `segment_start_ms` | INTEGER | Milliseconds from original video start |
| `segment_end_ms` | INTEGER | Milliseconds from original video start |
| `playbacks_at_start` | INTEGER |  |
| `playbacks_at_end` | INTEGER |  |
| `cta_clicks` | INTEGER |  |
| `reported_on` | TEXT | Publication date |

Indexes: UNIQUE on (`segment_report_id`) as the primary key. No foreign keys.

## Required joins

1. Request `case_id` -> scopes.
2. Scope `scope_id` -> deliveries.
3. Delivery `ad_id` -> ad catalog.
4. Ad `campaign_id` -> campaign brief/request.
5. Delivery `delivery_id` -> outcomes, secondary reports, AB arms, and video segments.
6. Scope/ad pair -> ad limits.
