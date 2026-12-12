from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest

from code.config import ProjectPaths
from code.data.brief_loader import load_briefs
from code.data.catalog import DataCatalog
from code.data.csv_loader import CsvLoader, CsvValidationError
from code.data.database import DatabaseCatalogError, SQLiteCatalog
from code.data.media_catalog import build_media_catalog


ROOT = Path(__file__).resolve().parents[1]


def _dataset_hashes(dataset_root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(item for item in dataset_root.rglob("*") if item.is_file()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result[path.relative_to(dataset_root).as_posix()] = digest
    return result


def test_real_csv_inputs_and_sample_pair_validate() -> None:
    catalog = DataCatalog(ProjectPaths.from_root(ROOT))

    assert len(catalog.requests.records) == 500
    assert len(catalog.requests_by_id) == 500
    assert len(catalog.sample_requests.records) == 37
    assert len(catalog.sample_output.records) == 37
    assert set(catalog.sample_requests_by_id) == set(catalog.sample_output_by_id)
    assert catalog.requests.columns == (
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


def test_csv_loader_rejects_bad_columns_duplicate_ids_and_malformed_json(tmp_path: Path) -> None:
    bad_requests = tmp_path / "requests.csv"
    bad_requests.write_text(f"case_id,unexpected\n{uuid4().hex},x\n", encoding="utf-8")
    with pytest.raises(CsvValidationError, match="column mismatch"):
        CsvLoader().load_requests(bad_requests)

    empty_requests = tmp_path / "empty.csv"
    empty_requests.write_text(
        "case_id,campaign_id,question,as_of,decision_deadline,budget_usd,objective,"
        "success_event,outcome_value_usd,incentive_cost_usd,secondary_metric,"
        "secondary_operator,secondary_limit_pct\n",
        encoding="utf-8",
    )
    with pytest.raises(CsvValidationError, match="no request records"):
        CsvLoader().load_requests(empty_requests)

    duplicate_requests = tmp_path / "duplicate.csv"
    headers = ",".join(
        [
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
        ]
    )
    duplicate_id = uuid4().hex
    campaign_id = uuid4().hex
    row = f"{duplicate_id},{campaign_id},q,2026-01-01,2026-01-02,10,obj,event,,,metric,<=,5"
    duplicate_requests.write_text(f"{headers}\n{row}\n{row}\n", encoding="utf-8")
    with pytest.raises(CsvValidationError, match="duplicate case_id"):
        CsvLoader().load_requests(duplicate_requests)

    bad_json = tmp_path / "output.csv"
    bad_json.write_text(
        "case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,"
        "creative_recommendations_json,comparisons_json,evidence_refs_json,rationale\n"
        f'{uuid4().hex},"not-json",0,[],[],[],[],reason\n',
        encoding="utf-8",
    )
    with pytest.raises(CsvValidationError, match="invalid JSON"):
        CsvLoader().load_sample_output(bad_json)


def test_discovery_inspection_and_queries_are_read_only() -> None:
    dataset_root = ROOT / "dataset"
    before = _dataset_hashes(dataset_root)
    databases = SQLiteCatalog(dataset_root)

    assert databases.database_paths
    for path in databases.database_paths:
        metadata = databases.inspect(path)
        assert metadata.tables
        assert all(table.row_count >= 0 for table in metadata.tables)
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
            with pytest.raises(sqlite3.OperationalError, match="readonly"):
                connection.execute("CREATE TABLE should_not_be_created (id INTEGER)")

    rows = databases.fetch_rows(
        "ads.sqlite",
        "ads",
        where={"ad_id": "' OR 1=1 --"},
        columns=("ad_id",),
    )
    assert rows == []
    with pytest.raises(DatabaseCatalogError, match="does not exist"):
        databases.fetch_rows("ads.sqlite", "missing_table")
    assert _dataset_hashes(dataset_root) == before


def test_database_discovery_uses_file_signature_and_quotes_identifiers(tmp_path: Path) -> None:
    dataset_root = tmp_path / "dataset"
    dataset_root.mkdir()
    unusual_path = dataset_root / "valid-without-sqlite-extension.bin"
    with closing(sqlite3.connect(unusual_path)) as connection:
        connection.execute('CREATE TABLE "select;--" ("odd""column" TEXT PRIMARY KEY)')
        connection.execute('INSERT INTO "select;--" ("odd""column") VALUES (?)', ("value",))
        connection.commit()

    databases = SQLiteCatalog(dataset_root)

    assert databases.database_paths == (unusual_path.resolve(),)
    metadata = databases.inspect(unusual_path)
    assert metadata.tables[0].name == "select;--"
    assert metadata.tables[0].primary_key == ('odd"column',)
    assert databases.fetch_rows(
        unusual_path,
        "select;--",
        where={'odd"column': "value"},
        columns=('odd"column',),
    ) == [{'odd"column': "value"}]


def test_logical_relationships_and_brief_mappings_are_evidence_based(tmp_path: Path) -> None:
    catalog = DataCatalog(ProjectPaths.from_root(ROOT))

    assert all(not result.missing_schema for result in catalog.logical_links)
    assert all(not result.unmatched_values for result in catalog.logical_links)
    scope_case_link = catalog.csv_relationship_stats["case_scopes.case_id -> request case_id"]
    assert scope_case_link["source_values"] > 0
    assert scope_case_link["unmatched_values"] == 0
    assert set(catalog.briefs.by_campaign_id) == {
        request.campaign_id for request in catalog.requests.records
    } | {request.campaign_id for request in catalog.sample_requests.records}
    for request in catalog.requests.records:
        brief = catalog.get_brief(request.campaign_id)
        assert brief is not None
        assert request.campaign_id in brief.campaign_ids

    brief_dir = tmp_path / "briefs"
    brief_dir.mkdir()
    (brief_dir / "missing_id.md").write_text("# No identifier\n", encoding="utf-8")
    parsed = load_briefs(brief_dir, relative_to=tmp_path)
    assert any("no recognized Campaign ID" in warning for warning in parsed.warnings)


def test_media_catalog_resolves_ads_references_without_opening_assets() -> None:
    catalog = DataCatalog(ProjectPaths.from_root(ROOT))

    assert catalog.media.assets
    assert catalog.media.referenced_paths
    assert not catalog.media.missing_references
    assert all(asset.size_bytes > 0 for asset in catalog.media.assets)
    assert {asset.media_type for asset in catalog.media.assets} <= {"image", "video", "other"}

    missing = build_media_catalog(
        ROOT / "dataset" / "media",
        dataset_root=ROOT / "dataset",
        referenced_paths=("media/not-present.jpg",),
    )
    assert missing.missing_references == ("media/not-present.jpg",)
    assert any("does not exist" in warning for warning in missing.warnings)


def test_catalog_warnings_are_explicit_and_reports_describe_actual_inventory(tmp_path: Path) -> None:
    catalog = DataCatalog(ProjectPaths.from_root(ROOT))
    summary = catalog.summary()

    assert summary["sqlite_databases"] == len(catalog.databases.database_paths)
    assert summary["tables"] == sum(len(db.tables) for db in catalog.database_metadata.values())
    assert summary["logical_link_mismatches"] == 0
    assert summary["csv_relationship_mismatches"] == 0
    assert summary["campaign_relationship_mismatches"] == 0
    assert summary["warnings"] == 0
    assert "SQLite files detected by SQLite file signature" in catalog.render_data_catalog()
    assert "Warnings" in catalog.render_data_quality_report()
    assert catalog.get_request(next(iter(catalog.requests_by_id))).case_id in catalog.requests_by_id
    with pytest.raises(KeyError, match="Sample request/output pair not found"):
        catalog.get_sample_case(uuid4().hex)

    output_paths = catalog.write_reports()
    assert all(path.is_file() for path in output_paths)
    assert all(path.is_relative_to(ROOT / "docs") for path in output_paths)
