from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import ValidationError

from code.data.records import MarketingRequest, SampleOutputRecord


REQUEST_COLUMNS = (
    "case_id",
    "campaign_id",
    "question",
    "as_of",
    "decision_deadline",
    "budget_usd",
    "objective",
    "success_event",
    "outcome_value_usd",
    "incentive_cost_usd",
    "secondary_metric",
    "secondary_operator",
    "secondary_limit_pct",
)

OUTPUT_COLUMNS = (
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
)

RecordT = TypeVar("RecordT")


class CsvValidationError(ValueError):
    """Raised when an input CSV does not satisfy its declared contract."""


@dataclass(frozen=True)
class CsvTable(Generic[RecordT]):
    path: Path
    columns: tuple[str, ...]
    source_rows: tuple[dict[str, str], ...]
    records: tuple[RecordT, ...]


class CsvLoader:
    def load_requests(self, path: str | Path) -> CsvTable[MarketingRequest]:
        headers, rows = self._read(path, REQUEST_COLUMNS)
        records: list[MarketingRequest] = []
        for line_number, row in enumerate(rows, start=2):
            try:
                record = MarketingRequest.model_validate(row)
            except ValidationError as exc:
                raise CsvValidationError(f"{path}:{line_number}: {exc}") from exc
            records.append(record)
        if not records:
            raise CsvValidationError(f"{path}: no request records found")
        self._ensure_unique_ids(path, records)
        return CsvTable(Path(path), headers, tuple(rows), tuple(records))

    def load_sample_output(self, path: str | Path) -> CsvTable[SampleOutputRecord]:
        headers, rows = self._read(path, OUTPUT_COLUMNS)
        records: list[SampleOutputRecord] = []
        json_columns = (
            "allocations_json",
            "decision_metrics_json",
            "creative_recommendations_json",
            "comparisons_json",
            "evidence_refs_json",
        )
        for line_number, source_row in enumerate(rows, start=2):
            parsed = dict(source_row)
            for column in json_columns:
                try:
                    parsed[column] = json.loads(source_row[column])
                except json.JSONDecodeError as exc:
                    raise CsvValidationError(
                        f"{path}:{line_number}: invalid JSON in {column}: {exc}"
                    ) from exc
            try:
                record = SampleOutputRecord.model_validate(parsed)
            except ValidationError as exc:
                raise CsvValidationError(f"{path}:{line_number}: {exc}") from exc
            records.append(record)
        if not records:
            raise CsvValidationError(f"{path}: no sample output records found")
        self._ensure_unique_ids(path, records)
        return CsvTable(Path(path), headers, tuple(rows), tuple(records))

    @staticmethod
    def _read(path: str | Path, required_columns: tuple[str, ...]) -> tuple[tuple[str, ...], list[dict[str, str]]]:
        source = Path(path)
        if not source.is_file():
            raise FileNotFoundError(f"Required CSV is missing: {source}")
        try:
            with source.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.reader(handle, strict=True)
                try:
                    headers = next(reader)
                except StopIteration as exc:
                    raise CsvValidationError(f"{source}: file is empty") from exc
                if len(headers) != len(set(headers)):
                    raise CsvValidationError(f"{source}: duplicate column names")
                missing = sorted(set(required_columns) - set(headers))
                unexpected = sorted(set(headers) - set(required_columns))
                if missing or unexpected:
                    raise CsvValidationError(
                        f"{source}: column mismatch; missing={missing}, unexpected={unexpected}"
                    )

                rows: list[dict[str, str]] = []
                for line_number, values in enumerate(reader, start=2):
                    if len(values) != len(headers):
                        raise CsvValidationError(
                            f"{source}:{line_number}: expected {len(headers)} fields, got {len(values)}"
                        )
                    rows.append(dict(zip(headers, values, strict=True)))
        except (UnicodeDecodeError, csv.Error) as exc:
            raise CsvValidationError(f"{source}: malformed CSV: {exc}") from exc
        return tuple(headers), rows

    @staticmethod
    def _ensure_unique_ids(path: str | Path, records: list[object]) -> None:
        ids = [getattr(record, "case_id", None) for record in records]
        missing_rows = [index + 2 for index, value in enumerate(ids) if not value]
        if missing_rows:
            raise CsvValidationError(f"{path}: missing case_id on rows {missing_rows}")
        seen: set[str] = set()
        duplicates: set[str] = set()
        for case_id in ids:
            if case_id in seen:
                duplicates.add(case_id)
            seen.add(case_id)
        if duplicates:
            raise CsvValidationError(f"{path}: duplicate case_id values {sorted(duplicates)}")
