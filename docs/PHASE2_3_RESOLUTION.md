# Phase 2.3 — Final Architecture Blocker Resolution

## Scope and verdict

This note resolves only findings H8 and M10 from [PHASE2_2_SECOND_REVIEW.md](./PHASE2_2_SECOND_REVIEW.md). Corrections are architectural requirements in [PHASE2_ARCHITECTURE.md](./PHASE2_ARCHITECTURE.md); no application implementation or solver run is claimed. No objective coefficient, fee trigger, allocation granularity, cap meaning, or output precision is inferred where the source documents do not provide one.

| Finding | Required correction | Exact architecture correction | Disposition and remaining gate |
|---|---|---|---|
| **H8 — High: fractional objective and fee activation** | Define a valid CPO model; identify when LP is insufficient; model source-authorized continuous/integer allocations, fixed-fee activation, caps, budget, eligibility, guardrails, zero/unavailable outcomes, and infeasibility. | [Budget and shared-cap constraints](./PHASE2_ARCHITECTURE.md#budget-and-shared-cap-constraints) defines `x_i`, unallocated `u_k`, block integer `n_i`, and optional activation binary `y_i`, with source-defined minimum/maximum links. [Objective and tie-break policy](./PHASE2_ARCHITECTURE.md#objective-and-tie-break-policy) defines `min C(x,y)/Q(x)` for authorized projected outcomes only. [When to optimize and when to withhold](./PHASE2_ARCHITECTURE.md#when-to-optimize-and-when-to-withhold) distinguishes LP, continuous linear-fractional transforms, and globally solved mixed-integer fractional/discrete formulations. | **Resolved as an architecture design.** No plain LP may stand in for CPO optimization. Phase 3 must use a supported, globally certified formulation and fail closed if source rules or solver capabilities do not support it. |
| **M10 — Medium: SQLite REAL and Decimal** | Specify reproducible conversion without claiming recovery of the original decimal text; define Decimal arithmetic, invalid/missing/zero behavior, rounding, solver conversion, and independent reconciliation. | [Financial normalization and precision](./PHASE2_ARCHITECTURE.md#financial-normalization-and-precision-m10) parses CSV lexemes directly and canonicalizes finite SQLite floats with `Decimal(str(value))`, explicitly recording that this does not restore lost lexical precision. It specifies Decimal-only monetary calculations, no implicit quantization, exact ratio handling, fail-closed inexact serialization, non-finite/missing/zero semantics, non-authoritative floating solver candidates, and an independent exact budget/cap validator. | **Resolved as a deterministic normalization policy, not as recovered source precision.** Output currency precision/rounding remains unspecified by the contract; required inexact numeric output must remain blocked until authoritative precision is established. |

## H8 model and solver gate

For request `k`, candidate `i` has allocation `x_i >= 0` and unallocated remainder `u_k >= 0`, with:

```text
sum_i x_i + u_k = B_k
x_i = 0 unless candidate i is allocation-ready
sum_(i in scope s) x_i <= applicable shared scope cap
x_i <= applicable exact (scope, ad) cap
```

Continuous allocation is the default only where the source allows it. Source-defined blocks use integer `n_i` and `x_i = q_i*n_i`. A binary `y_i` is introduced only for an evidenced activation/fee trigger and linked using source-defined `m_i` and verified `U_i`: `m_i*y_i <= x_i <= U_i*y_i`. If a fee is triggered by any positive allocation but the source supplies no minimum or exact discrete activation rule, do not invent an epsilon; that optimization path is unsupported.

Historical CPO remains historical spend divided by confirmed outcomes. For a future plan, `Q(x)` can contain only request-authorized projected outcomes. The CPO model is:

```text
minimize C(x,y) / Q(x)
subject to the applicable eligibility, guardrail, budget, cap, and allocation rules
and Q(x) > 0
```

`C` defaults to rollout spend. Add a fixed fee only if the request explicitly defines it as part of the CPO numerator; a fee included in another objective is not automatically included. The ratio has no value when `Q` is zero, pending, unavailable, or unsupported. Do not rank such a plan as zero-cost or zero-CPO. If no feasible positive-projection plan exists, retain the budget as unallocated.

A plain LP suffices only for linear objectives and linear constraints. For affine `C` and `Q`, a continuous linear-fractional transformation is allowed only with a bounded feasible domain, source-supported positive denominator, and an attained optimum. Binary activation, integer blocks, or stepwise `floor` projections require a globally solved mixed-integer fractional/discrete model or exact finite enumeration of source-authorized choices. Dinkelbach-style iterations are permitted only when each subproblem is globally solved and positive-denominator and convergence checks pass. No local-only solver, surrogate linear objective, arbitrary tolerance, unsupported coefficient, or unverified candidate may be called optimal.

An optional-placement plan can always withhold budget as `x_i=0, u_k=B_k`, assuming a valid nonnegative budget. If hard source-mandated requirements make that plan infeasible, surface a blocking infeasibility; do not emit a success-shaped allocation. An infeasible/failed optimizer must never trigger unconstrained or LLM-generated spend.

## M10 numeric policy and precision gate

CSV monetary fields are parsed from preserved raw text directly into `Decimal`. SQLite `REAL` fields arrive through `sqlite3` as binary floating-point values; finite values are normalized using the shortest round-tripping decimal representation `Decimal(str(value))`. This makes subsequent calculations deterministic against the chosen normalized value; it **does not recover the original SQLite decimal spelling or precision**. Preserve both the original representation and normalized string.

Use `Decimal` for monetary sums, differences, products, cap/budget comparisons, allocation totals, fee totals, and conservation. Use an explicit context sized to the operation, trapping `Inexact`/`Rounded` during monetary operations. Do not quantize to cents or round intermediates. Keep a non-terminating ratio as exact numerator/denominator and do not serialize an approximation without an authoritative output precision/rounding rule. Output schema currently supplies no such rule, so required inexact numeric cells block publication rather than receiving an invented scale.

Reject malformed and non-finite source/solver values. Missing budget is invalid; missing cap is unknown, not unlimited; zero is a measured numeric value, not null. A zero confirmed outcome count remains zero while CPO is undefined/unavailable; pending, incomplete, and unavailable values are not zero. Never mix float arithmetic with Decimal after normalization. A float-based optimizer may propose candidates only; normalize and independently recheck them exactly, reject rather than tolerance-adjust any violation, and do not claim optimality if solver precision cannot certify the required model.

The independent validator reparses original request text and source SQLite values, applies the same versioned conversion, parses output monetary tokens as `Decimal`, and recomputes budget conservation and each applicable cap without writer helpers. Exact reconciliation is only against the canonical normalized values; if unrecoverable SQLite precision is material to a cap decision, fail closed. No result here resolves the authoritative output-rounding rule.

## Final review request

Request a final independent architecture review of the H8 and M10 corrections before Phase 3. That review should challenge the fractional-programming conditions, activation links, solver certification, Decimal normalization, and the explicit output-precision gate. This resolution does not authorize implementation, pipeline execution, or generated predictions.
