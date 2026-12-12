from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class StrictRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class MarketingRequest(StrictRecord):
    case_id: str
    campaign_id: str
    question: str
    as_of: date
    decision_deadline: date
    budget_usd: Decimal
    objective: str
    success_event: str
    outcome_value_usd: Decimal | None
    incentive_cost_usd: Decimal | None
    secondary_metric: str
    secondary_operator: str
    secondary_limit_pct: Decimal

    @field_validator(
        "budget_usd",
        "outcome_value_usd",
        "incentive_cost_usd",
        "secondary_limit_pct",
        mode="before",
    )
    @classmethod
    def parse_decimal(cls, value: Any) -> Decimal | None:
        if value is None or value == "":
            return None
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Expected a numeric value, got {value!r}") from exc
        if not result.is_finite():
            raise ValueError("Numeric values must be finite")
        return result

    @field_validator("case_id", "campaign_id", "question", "objective", "success_event", "secondary_metric")
    @classmethod
    def require_nonempty(cls, value: str) -> str:
        if not value:
            raise ValueError("Value must not be empty")
        return value

    @field_validator("secondary_operator")
    @classmethod
    def validate_operator(cls, value: str) -> str:
        if value not in {"<=", ">="}:
            raise ValueError("Expected '<=' or '>='")
        return value


class SampleOutputRecord(StrictRecord):
    case_id: str
    allocations_json: list[dict[str, Any]]
    unallocated_budget_usd: Decimal
    decision_metrics_json: list[dict[str, Any]]
    creative_recommendations_json: list[dict[str, Any]]
    comparisons_json: list[dict[str, Any]]
    evidence_refs_json: list[dict[str, Any]]
    rationale: str

    @field_validator("unallocated_budget_usd", mode="before")
    @classmethod
    def parse_unallocated_budget(cls, value: Any) -> Decimal:
        try:
            result = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Expected a numeric value, got {value!r}") from exc
        if not result.is_finite():
            raise ValueError("Numeric values must be finite")
        return result

    @field_validator(
        "allocations_json",
        "decision_metrics_json",
        "creative_recommendations_json",
        "comparisons_json",
        "evidence_refs_json",
        mode="before",
    )
    @classmethod
    def require_object_array(cls, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
            raise ValueError("Expected a JSON array containing only objects")
        return value

    @field_validator("case_id", "rationale")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        if not value:
            raise ValueError("Value must not be empty")
        return value
