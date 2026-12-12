from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from code.config import ProjectPaths
from code.data.brief_loader import BriefCatalog, load_briefs
from code.data.csv_loader import CsvLoader, CsvTable
from code.data.database import (
    DatabaseCatalogError,
    DatabaseMetadata,
    LinkValidation,
    LogicalLink,
    SQLiteCatalog,
)
from code.data.media_catalog import MediaCatalog, build_media_catalog
from code.data.records import MarketingRequest, SampleOutputRecord


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class CatalogWarning:
    category: str
    message: str


class DataCatalog:
    """Loads source catalogs and provides read-only query access."""

    def __init__(self, paths: ProjectPaths):
        self.paths = paths
        self.csv_loader = CsvLoader()
        self.requests: CsvTable[MarketingRequest] = self.csv_loader.load_requests(paths.scored_requests)
        self.sample_requests: CsvTable[MarketingRequest] = self.csv_loader.load_requests(paths.sample_requests)
        self.sample_output: CsvTable[SampleOutputRecord] = self.csv_loader.load_sample_output(paths.sample_output)
        self.requests_by_id = {record.case_id: record for record in self.requests.records}
        self.sample_requests_by_id = {record.case_id: record for record in self.sample_requests.records}
        self.sample_output_by_id = {record.case_id: record for record in self.sample_output.records}

        self.databases = SQLiteCatalog(paths.dataset)
        self.database_metadata: dict[str, DatabaseMetadata] = {}
        self.briefs: BriefCatalog = load_briefs(paths.briefs, relative_to=paths.root)
        self.media: MediaCatalog
        self.logical_links: tuple[LinkValidation, ...]
        self.warnings: list[CatalogWarning] = []
        self.csv_relationship_stats: dict[str, dict[str, int]] = {}
        self.campaign_relationship_stats: dict[str, dict[str, int]] = {}
        self._inspect_databases()
        self._validate_csv_relationships()
        self._validate_campaign_relationships()
        self._validate_database_relationships()
        self.media = self._build_media_catalog()
        self._collect_component_warnings()

    def _inspect_databases(self) -> None:
        for path in self.databases.database_paths:
            try:
                relative_path = path.relative_to(self.paths.dataset).as_posix()
                self.database_metadata[relative_path] = self.databases.inspect(path)
            except (OSError, sqlite3.Error, RuntimeError) as exc:
                self.warnings.append(
                    CatalogWarning("database", f"Could not inspect {path}: {exc}")
                )

    def _validate_csv_relationships(self) -> None:
        scored_ids = set(self.requests_by_id)
        sample_request_ids = set(self.sample_requests_by_id)
        sample_output_ids = set(self.sample_output_by_id)
        if sample_request_ids != sample_output_ids:
            missing = sorted(sample_request_ids - sample_output_ids)
            extra = sorted(sample_output_ids - sample_request_ids)
            self.warnings.append(
                CatalogWarning(
                    "csv_relationship",
                    f"Sample request/output case IDs differ; missing_output={missing}, extra_output={extra}",
                )
            )
        if len(scored_ids) != len(self.requests.records):
            self.warnings.append(CatalogWarning("csv_quality", "Scored request IDs are not unique"))

        scopes = self._first_table("case_scopes.sqlite", "case_scopes")
        if scopes is None:
            self.warnings.append(
                CatalogWarning("logical_relationship", "case_scopes.sqlite is missing the case_scopes table")
            )
        elif "case_id" not in {column.name for column in scopes.columns}:
            self.warnings.append(
                CatalogWarning("logical_relationship", "case_scopes.case_scopes table is missing case_id")
            )
        else:
            rows = self.databases.fetch_rows(
                "case_scopes.sqlite", "case_scopes", columns=("case_id",)
            )
            known_ids = scored_ids | sample_request_ids
            referenced = {row["case_id"] for row in rows if row["case_id"] is not None}
            unmatched = sorted(referenced - known_ids)
            self.csv_relationship_stats["case_scopes.case_id -> request case_id"] = {
                "source_values": len(referenced),
                "matched_values": len(referenced & known_ids),
                "unmatched_values": len(unmatched),
                "null_rows": sum(row["case_id"] is None for row in rows),
            }
            if unmatched:
                self.warnings.append(
                    CatalogWarning(
                        "logical_relationship",
                        f"case_scopes.case_id contains {len(unmatched)} IDs absent from scored/sample requests: "
                        f"{unmatched[:10]}",
                    )
                )

    def _validate_campaign_relationships(self) -> None:
        for warning in self.briefs.warnings:
            self.warnings.append(CatalogWarning("brief", warning))
        campaign_ids = {request.campaign_id for request in self.requests.records}
        for request in self.sample_requests.records:
            campaign_ids.add(request.campaign_id)
        self.campaign_relationship_stats["request campaign_id -> brief Campaign ID"] = {
            "source_values": len(campaign_ids),
            "matched_values": len(campaign_ids & set(self.briefs.by_campaign_id)),
            "unmatched_values": len(campaign_ids - set(self.briefs.by_campaign_id)),
        }
        for campaign_id in sorted(campaign_ids - set(self.briefs.by_campaign_id)):
            self.warnings.append(
                CatalogWarning("brief_relationship", f"No unique campaign brief found for {campaign_id}")
            )

        ads_table = self._first_table("ads.sqlite", "ads")
        if ads_table is None:
            self.warnings.append(
                CatalogWarning("brief_relationship", "ads.sqlite is missing the ads table")
            )
        elif "campaign_id" not in {column.name for column in ads_table.columns}:
            self.warnings.append(
                CatalogWarning("brief_relationship", "ads table is missing campaign_id")
            )
        else:
            rows = self.databases.fetch_rows("ads.sqlite", "ads", columns=("campaign_id",))
            catalog_campaigns = {row["campaign_id"] for row in rows if row["campaign_id"] is not None}
            unmatched = sorted(catalog_campaigns - set(self.briefs.by_campaign_id))
            self.campaign_relationship_stats["ad campaign_id -> brief Campaign ID"] = {
                "source_values": len(catalog_campaigns),
                "matched_values": len(catalog_campaigns & set(self.briefs.by_campaign_id)),
                "unmatched_values": len(unmatched),
            }
            if unmatched:
                self.warnings.append(
                    CatalogWarning(
                        "brief_relationship",
                        f"Ad catalog campaign IDs without a unique brief: {unmatched}",
                    )
                )

    def _validate_database_relationships(self) -> None:
        links = (
            LogicalLink(
                "delivery_report.sqlite", "delivery_report", "scope_id",
                "case_scopes.sqlite", "case_scopes", "scope_id",
            ),
            LogicalLink(
                "delivery_report.sqlite", "delivery_report", "ad_id",
                "ads.sqlite", "ads", "ad_id",
            ),
            LogicalLink(
                "outcome_reports.sqlite", "outcome_reports", "delivery_id",
                "delivery_report.sqlite", "delivery_report", "delivery_id",
            ),
            LogicalLink(
                "secondary_reports.sqlite", "secondary_reports", "delivery_id",
                "delivery_report.sqlite", "delivery_report", "delivery_id",
            ),
            LogicalLink(
                "ab_tests.sqlite", "ab_tests", "delivery_id",
                "delivery_report.sqlite", "delivery_report", "delivery_id",
            ),
            LogicalLink(
                "video_segment_metrics.sqlite", "video_segment_metrics", "delivery_id",
                "delivery_report.sqlite", "delivery_report", "delivery_id",
            ),
            LogicalLink(
                "ad_limits.sqlite", "ad_limits", "scope_id",
                "case_scopes.sqlite", "case_scopes", "scope_id",
            ),
            LogicalLink(
                "ad_limits.sqlite", "ad_limits", "ad_id",
                "ads.sqlite", "ads", "ad_id",
            ),
        )
        self.logical_links = self.databases.validate_logical_links(links)
        for result in self.logical_links:
            if result.missing_schema:
                self.warnings.append(
                    CatalogWarning("logical_relationship", result.missing_schema)
                )
            elif result.unmatched_values:
                self.warnings.append(
                    CatalogWarning(
                        "logical_relationship",
                        f"{result.link.source_database}.{result.link.source_table}."
                        f"{result.link.source_column} has {len(result.unmatched_values)} unmatched IDs: "
                        f"{list(result.unmatched_values[:10])}",
                    )
                )

    def _build_media_catalog(self) -> MediaCatalog:
        ads_table = self._first_table("ads.sqlite", "ads")
        if ads_table is None or "media_path" not in {column.name for column in ads_table.columns}:
            if ads_table is not None:
                self.warnings.append(
                    CatalogWarning("media_reference", "ads table is missing media_path")
                )
            return build_media_catalog(self.paths.media, dataset_root=self.paths.dataset)
        rows = self.databases.fetch_rows("ads.sqlite", "ads", columns=("media_path",))
        refs = [row["media_path"] for row in rows if row["media_path"]]
        return build_media_catalog(
            self.paths.media,
            dataset_root=self.paths.dataset,
            referenced_paths=refs,
        )

    def _collect_component_warnings(self) -> None:
        for warning in self.databases.warnings:
            self.warnings.append(CatalogWarning("database_discovery", warning))
        for warning in self.media.warnings:
            self.warnings.append(CatalogWarning("media", warning))
        if self.media.missing_references:
            self.warnings.append(
                CatalogWarning(
                    "media_reference",
                    f"{len(self.media.missing_references)} ad media references do not resolve: "
                    f"{list(self.media.missing_references[:10])}",
                )
            )
        for warning in self.warnings:
            LOGGER.warning("%s: %s", warning.category, warning.message)

    def _first_table(self, database_name: str, table_name: str):
        try:
            path = self.databases.path_for(database_name)
        except (DatabaseCatalogError, FileNotFoundError, ValueError):
            return None
        key = path.relative_to(self.paths.dataset).as_posix()
        metadata = self.database_metadata.get(key)
        return metadata.get_table(table_name) if metadata else None

    def get_request(self, case_id: str) -> MarketingRequest:
        try:
            return self.requests_by_id[case_id]
        except KeyError as exc:
            raise KeyError(f"Scored request not found: {case_id}") from exc

    def get_sample_case(self, case_id: str) -> tuple[MarketingRequest, SampleOutputRecord]:
        try:
            return self.sample_requests_by_id[case_id], self.sample_output_by_id[case_id]
        except KeyError as exc:
            raise KeyError(f"Sample request/output pair not found: {case_id}") from exc

    def get_brief(self, campaign_id: str):
        return self.briefs.get(campaign_id)

    def get_database_metadata(self, database: str | Path | None = None):
        if database is None:
            return dict(self.database_metadata)
        path = self.databases.path_for(database)
        key = path.relative_to(self.paths.dataset).as_posix()
        if key not in self.database_metadata:
            return self.databases.inspect(path)
        return self.database_metadata[key]

    def get_database_rows(self, database: str | Path, table: str, **query: Any) -> list[dict[str, Any]]:
        return self.databases.fetch_rows(database, table, **query)

    def summary(self) -> dict[str, Any]:
        return {
            "root": str(self.paths.root),
            "scored_requests": len(self.requests.records),
            "unique_scored_case_ids": len(self.requests_by_id),
            "sample_requests": len(self.sample_requests.records),
            "sample_output": len(self.sample_output.records),
            "sample_ids_match": set(self.sample_requests_by_id) == set(self.sample_output_by_id),
            "sqlite_databases": len(self.databases.database_paths),
            "tables": sum(len(database.tables) for database in self.database_metadata.values()),
            "campaign_briefs": len(self.briefs.briefs),
            "unique_campaign_brief_mappings": len(self.briefs.by_campaign_id),
            "media_files": len(self.media.assets),
            "media_references": len(self.media.referenced_paths),
            "missing_media_references": len(self.media.missing_references),
            "logical_links_checked": len(self.logical_links),
            "logical_link_mismatches": sum(bool(item.unmatched_values or item.missing_schema) for item in self.logical_links),
            "csv_relationship_mismatches": sum(
                stats["unmatched_values"] > 0 for stats in self.csv_relationship_stats.values()
            ),
            "campaign_relationship_mismatches": sum(
                stats["unmatched_values"] > 0 for stats in self.campaign_relationship_stats.values()
            ),
            "warnings": len(self.warnings),
        }

    def render_data_catalog(self) -> str:
        summary = self.summary()
        lines = [
            "# Data Catalog",
            "",
            "Generated from the current repository inputs by `python -m code.main catalog --write-reports`.",
            "",
            "## Discovered sources",
            "",
            f"- Scored requests: {summary['scored_requests']} ({summary['unique_scored_case_ids']} unique IDs)",
            f"- Sample requests/output: {summary['sample_requests']} / {summary['sample_output']} "
            f"(IDs match: {summary['sample_ids_match']})",
            f"- SQLite files detected by SQLite file signature: {summary['sqlite_databases']}",
            f"- Database tables inspected: {summary['tables']}",
            f"- Campaign briefs: {summary['campaign_briefs']} files; "
            f"{summary['unique_campaign_brief_mappings']} unique campaign-ID mappings",
            f"- Media assets: {summary['media_files']}; catalog references: {summary['media_references']}; "
            f"missing references: {summary['missing_media_references']}",
            "",
            "## CSV contracts",
            "",
            f"- Request columns: `{', '.join(self.requests.columns)}`",
            f"- Sample output columns: `{', '.join(self.sample_output.columns)}`",
            "- CSV fields are retained in `source_rows`; validated typed records are exposed separately.",
            "",
            "## Read-only access",
            "",
            "- SQLite files are discovered using their 16-byte SQLite header, not filename suffix alone.",
            "- Connections use SQLite read-only URI mode; values are bound as parameters and identifiers are quoted.",
            "- Table/column discovery is dynamic; logical link validation is explicit and does not rely on declared foreign keys.",
            "",
            "## Database tables",
            "",
        ]
        for database_name in sorted(self.database_metadata):
            database = self.database_metadata[database_name]
            lines.extend([f"### `{database.path.relative_to(self.paths.root).as_posix()}`", ""])
            for table in database.tables:
                columns = ", ".join(
                    f"`{column.name}` {column.declared_type or 'UNDECLARED'}"
                    + (" NOT NULL" if column.not_null else "")
                    + (f" DEFAULT {column.default_value}" if column.default_value is not None else "")
                    for column in table.columns
                )
                lines.append(
                    f"- `{table.name}`: {table.row_count} rows; primary key "
                    f"`{', '.join(table.primary_key) if table.primary_key else '(none)'}`"
                )
                lines.append(f"  - Columns: {columns}")
                lines.append(
                    "  - Indexes: "
                    + (
                        "; ".join(
                            f"`{index.name}` ({'UNIQUE' if index.unique else 'non-unique'}; "
                            f"{', '.join(index.columns)})"
                            for index in table.indexes
                        )
                        if table.indexes else "(none)"
                    )
                )
                lines.append(
                    f"  - Declared foreign keys: {len(table.foreign_keys)}"
                )
            lines.append("")
        lines.extend(["## Logical relationship checks", ""])
        for label, stats in self.csv_relationship_stats.items():
            lines.append(
                f"- `{label}`: {stats['source_values']} distinct non-null source IDs; "
                f"{stats['matched_values']} matched; {stats['unmatched_values']} unmatched; "
                f"{stats['null_rows']} null rows."
            )
        for result in self.logical_links:
            label = (
                f"`{result.link.source_database}:{result.link.source_table}.{result.link.source_column}` "
                f"-> `{result.link.target_database}:{result.link.target_table}.{result.link.target_column}`"
            )
            if result.missing_schema:
                lines.append(f"- {label}: not checked ({result.missing_schema})")
            else:
                lines.append(
                    f"- {label}: {result.source_values} distinct source IDs; "
                    f"{len(result.unmatched_values)} unmatched"
                )
        for label, stats in self.campaign_relationship_stats.items():
            lines.append(
                f"- `{label}`: {stats['source_values']} distinct IDs; "
                f"{stats['matched_values']} matched; {stats['unmatched_values']} unmatched."
            )
        lines.extend(["", "## Campaign briefs and media", ""])
        for campaign_id, brief in sorted(self.briefs.by_campaign_id.items()):
            lines.append(f"- `{campaign_id}` -> `{brief.relative_path}`")
        lines.append("")
        lines.append(
            f"Media inventory paths are relative to `dataset/`; {len(self.media.unreferenced_assets)} "
            "files are not referenced in the ad catalog."
        )
        extensions: dict[str, int] = {}
        media_types: dict[str, int] = {}
        for asset in self.media.assets:
            extensions[asset.extension or "(none)"] = extensions.get(asset.extension or "(none)", 0) + 1
            media_types[asset.media_type] = media_types.get(asset.media_type, 0) + 1
        lines.append(
            "Media file types: "
            + ", ".join(f"`{key}` {value}" for key, value in sorted(extensions.items()))
            + "; classified as "
            + ", ".join(f"{key} {value}" for key, value in sorted(media_types.items()))
            + f". Total size: {sum(asset.size_bytes for asset in self.media.assets)} bytes."
        )
        return "\n".join(lines) + "\n"

    def render_data_quality_report(self) -> str:
        lines = [
            "# Data Quality Report",
            "",
            "Generated from the current repository inputs by `python -m code.main catalog --write-reports`.",
            "",
            "## CSV validation",
            "",
            f"- Scored request rows: {len(self.requests.records)}; unique IDs: {len(self.requests_by_id)}.",
            f"- Sample request rows: {len(self.sample_requests.records)}.",
            f"- Sample output rows: {len(self.sample_output.records)}.",
            f"- Sample case ID sets match: {set(self.sample_requests_by_id) == set(self.sample_output_by_id)}.",
            "- Required headers, CSV row widths, IDs, numeric/date fields, and sample JSON array/object shapes are validated.",
            "",
            "### Blank CSV fields by file",
            "",
        ]
        for label, table in (
            ("marketing_requests.csv", self.requests),
            ("sample_marketing_requests.csv", self.sample_requests),
            ("sample_output.csv", self.sample_output),
        ):
            lines.append(f"#### `{label}` ({len(table.records)} rows)")
            lines.append("")
            lines.append("| Column | Validated type | Blank values |")
            lines.append("|---|---|---:|")
            model = type(table.records[0]) if table.records else None
            field_types = {
                name: str(field.annotation).replace("typing.", "")
                for name, field in model.model_fields.items()
            } if model else {}
            for column in table.columns:
                blank_count = sum(not row[column] for row in table.source_rows)
                lines.append(
                    f"| `{column}` | `{field_types.get(column, 'unknown')}` | {blank_count} |"
                )
            lines.append("")
        lines.extend(
            [
            "## SQLite quality and nulls",
            "",
            f"- Databases detected: {len(self.databases.database_paths)}; metadata inspections succeeded: "
            f"{len(self.database_metadata)}.",
            "- Declared foreign keys: "
            + str(sum(len(table.foreign_keys) for db in self.database_metadata.values() for table in db.tables)),
            "",
            ]
        )
        for database_name in sorted(self.database_metadata):
            database = self.database_metadata[database_name]
            lines.append(f"### `{database_name}`")
            lines.append("")
            for table in database.tables:
                nulls = ", ".join(
                    f"`{name}` {count}" for name, count in table.null_counts.items() if count
                ) or "none"
                lines.append(
                    f"- `{table.name}`: {table.row_count} rows; null counts: {nulls}."
                )
            lines.append("")
        lines.extend(
            [
                "## Logical IDs",
                "",
                "Links are checked by explicit source/target identifiers. Null source IDs are omitted from unmatched-ID counts.",
                "",
            ]
        )
        for label, stats in self.csv_relationship_stats.items():
            status = "PASS" if stats["unmatched_values"] == 0 else "WARNING"
            lines.append(
                f"- `{label}`: {status} — {stats['source_values']} distinct non-null IDs; "
                f"{stats['matched_values']} matched; {stats['unmatched_values']} unmatched; "
                f"{stats['null_rows']} null rows."
            )
        for result in self.logical_links:
            label = (
                f"`{result.link.source_database}.{result.link.source_table}.{result.link.source_column}` "
                f"-> `{result.link.target_database}.{result.link.target_table}.{result.link.target_column}`"
            )
            if result.missing_schema:
                lines.append(f"- {label}: WARNING — {result.missing_schema}")
            elif result.unmatched_values:
                lines.append(
                    f"- {label}: WARNING — {len(result.unmatched_values)} unmatched IDs; "
                    f"examples: `{', '.join(map(str, result.unmatched_values[:10]))}`"
                )
            else:
                lines.append(f"- {label}: PASS — {result.source_values} distinct IDs matched.")
        for label, stats in self.campaign_relationship_stats.items():
            status = "PASS" if stats["unmatched_values"] == 0 else "WARNING"
            lines.append(
                f"- `{label}`: {status} — {stats['source_values']} distinct IDs; "
                f"{stats['matched_values']} matched; {stats['unmatched_values']} unmatched."
            )
        lines.extend(
            [
                "",
                "## Campaign briefs and media",
                "",
                f"- Brief mappings: {len(self.briefs.by_campaign_id)} unique; "
                f"unmatched/malformed brief warnings: {sum(item.category.startswith('brief') or item.category == 'brief' for item in self.warnings)}.",
                f"- Media files inventoried: {len(self.media.assets)}; missing catalog references: "
                f"{len(self.media.missing_references)}; unreferenced assets: {len(self.media.unreferenced_assets)}.",
                "",
                "## Warnings",
                "",
            ]
        )
        if self.warnings:
            for warning in self.warnings:
                lines.append(f"- **{warning.category}**: {warning.message}")
        else:
            lines.append("- None.")
        return "\n".join(lines) + "\n"

    def write_reports(self) -> tuple[Path, Path]:
        self.paths.docs.mkdir(parents=True, exist_ok=True)
        catalog_path = self.paths.docs / "DATA_CATALOG.md"
        quality_path = self.paths.docs / "DATA_QUALITY_REPORT.md"
        catalog_path.write_text(self.render_data_catalog(), encoding="utf-8", newline="\n")
        quality_path.write_text(self.render_data_quality_report(), encoding="utf-8", newline="\n")
        return catalog_path, quality_path

    def source_file_hashes(self) -> dict[str, str]:
        """Return content hashes of source inputs for read-only regression checks."""
        source_paths = [
            self.paths.scored_requests,
            self.paths.sample_requests,
            self.paths.sample_output,
            self.paths.dataset / "output.csv",
        ]
        source_paths.extend(self.databases.database_paths)
        for folder in (self.paths.briefs, self.paths.media):
            if folder.exists():
                source_paths.extend(path for path in folder.rglob("*") if path.is_file())
        hashes: dict[str, str] = {}
        for path in sorted(set(source_paths)):
            relative = path.resolve().relative_to(self.paths.root).as_posix()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            hashes[relative] = digest
        return hashes

    def to_json(self) -> str:
        return json.dumps(self.summary(), indent=2, sort_keys=True, default=str)
