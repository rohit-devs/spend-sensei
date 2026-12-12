# Phase 1 Relationship Map

Independent read-only verification of the supplied CSV, SQLite, and brief keys. None of the SQLite relationships below is declared as a foreign key. They are inferred from actual identifier matches. Counts are based on the complete current source tables and request CSVs.

## Counting definitions

- **Matching source records** counts non-null source rows whose key exists at the destination. **Orphans** are non-null source rows whose key does not exist there.
- **Distinct keys** counts distinct non-null source values. All ID destination columns in the direct links below have zero duplicate key values; therefore the number of destination matches for each source record is at most one.
- Repeated source keys are expected for one-to-many report/scope relationships. They are not treated as ambiguous when the destination key is unique.
- For the scope/ad limit table, the intended composite logical key is `(scope_id, ad_id)` and records are time-versioned. A join on the pair without an `effective_on` / `reported_on` cutoff can return multiple candidate limit rows.

## Request, scope, campaign, and brief links

| Source -> destination | Relationship | Source records / keys | Matching records | Orphan records / keys | Ambiguous joins |
|---|---|---:|---:|---:|---:|
| `case_scopes.case_id` -> scored + sample request `case_id` | Inferred; one request to many scopes | 1,194 non-null scope rows; 537 distinct IDs (45 additional scope rows have NULL `case_id`) | 1,194 scope rows / 537 request IDs | 0 rows / 0 IDs; every one of the 537 input cases has at least one scope | 0 destination duplicates. Multiple scopes are expected: 487 cases have >1, maximum 4. |
| request `campaign_id` -> unique brief `Campaign ID` | Inferred from the explicit ID parsed from the brief | 537 request rows; 30 distinct campaign IDs | 537 request rows | 0 | 0; each campaign ID maps to exactly one brief |
| `ads.campaign_id` -> unique brief `Campaign ID` | Inferred from the explicit ID parsed from the brief | 221 ad rows; 30 distinct campaign IDs | 221 ad rows | 0 | 0 |
| request `campaign_id` -> `ads.campaign_id` | Inferred; one request may match multiple campaign ads | 537 request rows; 30 campaign IDs | 3,956 request/ad row pairs | 0 requests without campaign ads | Expected one-to-many; no missing or ambiguous campaign IDs |
| sample request `case_id` -> `sample_output.case_id` | CSV ID match | 37 request rows and 37 output rows | 37 | 0 missing output IDs; 0 extra output IDs | 0 duplicate IDs on either side |

The 500 scored request IDs and 37 sample request IDs are disjoint (537 distinct IDs together). The campaign-to-brief map is one-to-one by explicit brief content, not by filename.

## Database logical links

| Source database.table.column -> destination database.table.column | Declared? | Source records | Distinct source keys | Matching source records | Orphan source records | Ambiguous source records |
|---|---|---:|---:|---:|---:|---:|
| `delivery_report.sqlite.delivery_report.scope_id` -> `case_scopes.sqlite.case_scopes.scope_id` | No; inferred | 2,155 | 1,236 | 2,155 | 0 | 0 |
| `delivery_report.sqlite.delivery_report.ad_id` -> `ads.sqlite.ads.ad_id` | No; inferred | 2,155 | 221 | 2,155 | 0 | 0 |
| `outcome_reports.sqlite.outcome_reports.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id` | No; inferred | 4,571 | 2,155 | 4,571 | 0 | 0 |
| `secondary_reports.sqlite.secondary_reports.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id` | No; inferred | 2,193 | 2,096 | 2,193 | 0 | 0 |
| `ab_tests.sqlite.ab_tests.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id` | No; inferred | 210 | 210 | 210 | 0 | 0 |
| `video_segment_metrics.sqlite.video_segment_metrics.delivery_id` -> `delivery_report.sqlite.delivery_report.delivery_id` | No; inferred | 594 | 270 | 594 | 0 | 0 |
| `ad_limits.sqlite.ad_limits.scope_id` -> `case_scopes.sqlite.case_scopes.scope_id` | No; inferred | 792 | 324 | 792 | 0 | 0 |
| `ad_limits.sqlite.ad_limits.ad_id` -> `ads.sqlite.ads.ad_id` | No; inferred | 792 | 94 | 792 | 0 | 0 |

For these direct identifier joins, each destination identifier is unique (0 duplicate destination key values), so there are no ambiguous identifier matches. All 2,155 deliveries join to one scope and one ad; for the 2,110 delivery rows whose scope has a non-null `case_id`, the case exists in the request CSVs and its `campaign_id` matches the joined ad's `campaign_id` (0 mismatches). The remaining 45 delivery rows belong to scopes with null `case_id`; they are not orphaned scope joins.

Of the 1,239 scopes, 1,236 appear in delivery data and 3 have no delivery row. Among scopes with deliveries, 637 have multiple deliveries and the maximum is 5, which is an expected one-to-many relationship.

`ab_tests.comparison_id` groups **210 rows into 98 comparisons**, and each comparison has exactly two distinct `arm_id` values. Fourteen comparisons have 3 delivery rows because one arm has 2 delivery IDs; thus there are 14 arm groups with multiple deliveries (maximum 2). The composite primary key `(comparison_id, arm_id, delivery_id)` is the record key, while `(comparison_id, arm_id)` is not unique. `ab-test_01` itself has exactly two records, one delivery per arm. The existing `docs/DATABASE_MAP.md` description that a comparison arm maps to one delivery is not universally true and should not be used as a constraint.

## Time-versioned limit-key ambiguity

`ad_limits(scope_id, ad_id)` contains 792 records and 424 distinct pairs. Every pair exists among the delivery `(scope_id, ad_id)` pairs. **194 pairs have multiple limit records**, accounting for 368 additional rows beyond one row per pair; the maximum is 3 records per pair. There are no duplicate `(scope_id, ad_id, effective_on, reported_on)` tuples. Thus the pair itself is not a unique limit-record key: selection must apply `effective_on` and `reported_on <= as_of`, as well as the request's exact scope/ad pair.

## Relationship implementation versus audit

`DataCatalog` explicitly checks the eight SQLite links above and checks request/brief and ad/brief campaign coverage. Its `LinkValidation` summary is based on distinct keys and unmatched values; it does not report row-level match counts, duplicate destination counts, fan-out, or time-versioned `(scope_id, ad_id)` multiplicity. The row counts and ambiguity findings in this document were independently computed from read-only SQLite queries.
