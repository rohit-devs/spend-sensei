# Decision Rules

## 1. Case and evidence boundaries

- One scored plan is required for every `marketing_requests.csv.case_id`; sample IDs are not automatically scored IDs.
- Use `request.campaign_id` to load the shared brief and campaign ads.
- Use `request.case_id` to retrieve that request's scopes.
- Do not use a record published after `as_of`. Delivery dates and report dates must also be consistent with the cutoff.
- Do not use a record whose settlement date is after `as_of` as confirmed. If `settles_on` is null and `reported_on <= as_of`, the record may be considered settled/confirmed under the data contract.
- Pending outcome/secondary values remain `pending` and must not affect confirmed allocation.
- `unavailable` is for missing data or zero denominator. `partial_window` and `projected` are only allowed when the request/evidence explicitly supports them.

## 2. Eligibility

- An allocation is eligible only when its scope is present for the request and `eligible = 1`.
- Scope language, audience, country/region, platform/channel, device/OS, and age-band fields must match the request and brief. A city/region label alone is insufficient; use the complete scope dimensions.
- Scope `max_spend_usd` is a placement cap when present.
- Ad-limit rows apply to the exact `(scope_id, ad_id)` pair. Respect `max_spend_usd`, `effective_on`, and `reported_on <= as_of`.
- If an ad-limit or scope cap is missing, it is not evidence of an unlimited cap. Apply only limits explicitly present and leave unsupported spending unallocated.
- Campaign and peer ads are separate: peer ad results are benchmarks only and never allocations unless the request's evidence shows the ad is an eligible campaign variant.

## 3. Primary objectives

### `cost_per_outcome`

- Match the request `success_event` exactly against outcome `event`.
- Use spend and qualifying outcomes from the same relevant delivery/delivery pool.
- Cost per outcome is historical spend divided by confirmed qualifying outcomes.
- If confirmed outcomes are zero, report spend and 0 and leave cost per outcome unavailable/blank rather than dividing by zero.
- Pool only deliveries that share the approved scope and the evidence supports pooling. Do not pool incompatible markets or attribution cohorts.

### `net_value`

- Use confirmed qualifying units and the request-specific signed `outcome_value_usd` or explicit net-value terms from the question.
- Count only qualifying units in the success event.
- Net value is qualifying units multiplied by the signed per-unit contribution, less the requested ad spend or incentive costs only where the request explicitly defines that calculation.
- Do not infer a contribution value if `outcome_value_usd` is null and the question does not provide one.

### `max_confirmed_outcomes`

- Maximize confirmed qualifying outcome count, subject to eligibility and secondary limits.
- When the request specifies fixed blocks, allocate only complete blocks at the signed block amount. Do not partial-allocate.
- When projection formulas are supplied, use the stated historical spend/outcome ratio and round projected counts down to a whole outcome.

## 4. Secondary metrics

- Match `request.secondary_metric` exactly against `secondary_reports.metric`.
- Calculate percentage as `100 * numerator / denominator`.
- Denominator zero or missing numerator means `unavailable` unless a recorded settled zero numerator supports a confirmed zero.
- `pending` when the row is reported but `settles_on > as_of` or numerator is null pending at cutoff.
- `partial_window` only when evidence/window fields explicitly show incomplete coverage.
- Apply `<=` as pass when value <= limit and `>=` as pass when value >= limit.
- Set `meets_limit = null` when evidence cannot establish pass/fail.
- Ineligible variants include confirmed/settled failures; pending secondary evidence cannot be used to establish eligibility today.

## 5. Budget, caps, and blocks

- Sum allocations must equal `budget_usd - unallocated_budget_usd`.
- Every allocation must be a USD amount supported by a scope and/or ad cap.
- Never use a proposed test cost as rollout spend.
- `unallocated_budget_usd` is the rollout remainder, not including test cost.
- For proposed tests, calculate estimated two-arm cost plus any explicitly listed one-time fee.
- Compare test cost against budget remaining after the rollout. Do not include test cost in rollout allocations.
- If no eligible, evidence-supported placement exists, keep the full budget unallocated.

## 6. Creative and comparisons

- Inspect copy, image, or video only when it could change the recommendation or is specifically requested.
- Use exact asset path from `ads.media_path`; do not invent assets.
- Video references use original-video milliseconds and format to valid timestamp text. Cite the exact `video_segment_metrics.segment_report_id` or delivery evidence.
- Credit a creative element only when the A/B design isolates it. Otherwise describe the full ads as changed.
- For a completed comparison, use `ab_tests` both arms, delivery IDs, primary/secondary evidence, and `reported_on <= as_of`.
- For a proposed test, use `status=proposed`, `comparison_id=null`, state varied/held-fixed, a decision rule, and cost/deadline fields only when the request supplies them.
- For language comparisons, verify ad-copy language and audience language setting.

## 7. Evidence status

- Outcome count status: confirmed if reported and settled by cutoff; pending if future settlement/null count pending; unavailable if missing or non-useful.
- Secondary status follows numerator/settlement evidence.
- Every material metric, allocation, eligibility statement, creative claim, or comparison claim should have a matching `evidence_refs_json` source ID.
- Valid source IDs include request/case IDs, brief IDs when actually stored, delivery IDs, report IDs, limit IDs, comparison IDs, scope IDs, segment IDs, and ad IDs. Unsupported IDs are invalid.
