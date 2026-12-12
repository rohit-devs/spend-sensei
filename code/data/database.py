from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


class DatabaseCatalogError(RuntimeError):
    """Raised when a discovered database cannot be read or inspected."""


@dataclass(frozen=True)
class ColumnMetadata:
    name: str
    declared_type: str
    not_null: bool
    default_value: Any
    primary_key_position: int


@dataclass(frozen=True)
class IndexMetadata:
    name: str
    unique: bool
    origin: str
    partial: bool
    columns: tuple[str, ...]


@dataclass(frozen=True)
class TableMetadata:
    name: str
    row_count: int
    columns: tuple[ColumnMetadata, ...]
    primary_key: tuple[str, ...]
    indexes: tuple[IndexMetadata, ...]
    foreign_keys: tuple[dict[str, Any], ...]
    null_counts: dict[str, int]


@dataclass(frozen=True)
class DatabaseMetadata:
    path: Path
    tables: tuple[TableMetadata, ...]

    def get_table(self, table_name: str) -> TableMetadata | None:
        return next((table for table in self.tables if table.name == table_name), None)


@dataclass(frozen=True)
class LogicalLink:
    source_database: str
    source_table: str
    source_column: str
    target_database: str
    target_table: str
    target_column: str


@dataclass(frozen=True)
class LinkValidation:
    link: LogicalLink
    source_values: int
    unmatched_values: tuple[Any, ...]
    missing_schema: str | None = None


def quote_identifier(identifier: str) -> str:
    if not identifier or "\x00" in identifier:
        raise ValueError("SQLite identifiers must be non-empty and contain no NUL")
    return '"' + identifier.replace('"', '""') + '"'


class SQLiteCatalog:
    """Discovers SQLite files and reads them using read-only connections."""

    SQLITE_HEADER = b"SQLite format 3\x00"

    def __init__(self, dataset_root: str | Path):
        self.dataset_root = Path(dataset_root).resolve()
        self.warnings: list[str] = []
        self.database_paths = self._discover_databases()
        self._paths_by_name: dict[str, list[Path]] = {}
        for path in self.database_paths:
            self._paths_by_name.setdefault(path.name, []).append(path)
        self._metadata_cache: dict[Path, DatabaseMetadata] = {}

    def _discover_databases(self) -> tuple[Path, ...]:
        if not self.dataset_root.is_dir():
            self.warnings.append(f"Dataset directory is missing: {self.dataset_root}")
            return ()
        found: list[Path] = []
        for path in sorted(item for item in self.dataset_root.rglob("*") if item.is_file()):
            try:
                with path.open("rb") as handle:
                    is_sqlite = handle.read(len(self.SQLITE_HEADER)) == self.SQLITE_HEADER
            except OSError as exc:
                self.warnings.append(f"Unable to inspect dataset file {path}: {exc}")
                continue
            if is_sqlite:
                found.append(path.resolve())
        return tuple(found)

    def path_for(self, database: str | Path) -> Path:
        if isinstance(database, Path):
            candidate = database.resolve()
        else:
            matches = self._paths_by_name.get(database, [])
            if len(matches) > 1:
                raise DatabaseCatalogError(f"Database filename is ambiguous: {database}")
            candidate = matches[0] if matches else None
            if candidate is None:
                candidate = (self.dataset_root / database).resolve()
        try:
            candidate.relative_to(self.dataset_root)
        except ValueError as exc:
            raise ValueError(f"Database path is outside dataset root: {candidate}") from exc
        if candidate not in self.database_paths:
            raise FileNotFoundError(f"SQLite database was not discovered: {candidate}")
        return candidate

    @staticmethod
    def _connect_readonly(path: Path) -> sqlite3.Connection:
        uri = path.resolve().as_uri() + "?mode=ro"
        try:
            connection = sqlite3.connect(uri, uri=True)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA query_only = ON")
            return connection
        except sqlite3.Error as exc:
            raise DatabaseCatalogError(f"Unable to open SQLite database read-only: {path}: {exc}") from exc

    def inspect(self, database: str | Path) -> DatabaseMetadata:
        path = self.path_for(database)
        if path in self._metadata_cache:
            return self._metadata_cache[path]
        try:
            with closing(self._connect_readonly(path)) as connection:
                table_names = [
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = ? ORDER BY name",
                        ("table",),
                    )
                ]
                tables = tuple(self._inspect_table(connection, name) for name in table_names)
        except sqlite3.Error as exc:
            raise DatabaseCatalogError(f"Unable to inspect database {path}: {exc}") from exc
        metadata = DatabaseMetadata(path, tables)
        self._metadata_cache[path] = metadata
        return metadata

    @staticmethod
    def _inspect_table(connection: sqlite3.Connection, table_name: str) -> TableMetadata:
        quoted_table = quote_identifier(table_name)
        raw_columns = connection.execute(f"PRAGMA table_info({quoted_table})").fetchall()
        columns = tuple(
            ColumnMetadata(
                name=row["name"],
                declared_type=row["type"] or "",
                not_null=bool(row["notnull"]),
                default_value=row["dflt_value"],
                primary_key_position=int(row["pk"]),
            )
            for row in raw_columns
        )
        primary_key = tuple(
            row["name"]
            for row in sorted(raw_columns, key=lambda item: int(item["pk"]))
            if int(row["pk"]) > 0
        )

        raw_indexes = connection.execute(f"PRAGMA index_list({quoted_table})").fetchall()
        indexes: list[IndexMetadata] = []
        for index in raw_indexes:
            index_name = index["name"]
            quoted_index = quote_identifier(index_name)
            index_columns = connection.execute(f"PRAGMA index_info({quoted_index})").fetchall()
            indexes.append(
                IndexMetadata(
                    name=index_name,
                    unique=bool(index["unique"]),
                    origin=index["origin"],
                    partial=bool(index["partial"]),
                    columns=tuple(item["name"] for item in index_columns if item["name"] is not None),
                )
            )

        raw_fks = connection.execute(f"PRAGMA foreign_key_list({quoted_table})").fetchall()
        foreign_keys = tuple(dict(row) for row in raw_fks)
        row_count = int(connection.execute(f"SELECT COUNT(*) FROM {quoted_table}").fetchone()[0])
        null_counts: dict[str, int] = {}
        for column in columns:
            quoted_column = quote_identifier(column.name)
            null_counts[column.name] = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM {quoted_table} WHERE {quoted_column} IS NULL"
                ).fetchone()[0]
            )
        return TableMetadata(
            name=table_name,
            row_count=row_count,
            columns=columns,
            primary_key=primary_key,
            indexes=tuple(indexes),
            foreign_keys=foreign_keys,
            null_counts=null_counts,
        )

    def fetch_rows(
        self,
        database: str | Path,
        table: str,
        *,
        where: Mapping[str, Any] | None = None,
        columns: Sequence[str] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        path = self.path_for(database)
        metadata = self.inspect(path)
        table_info = metadata.get_table(table)
        if table_info is None:
            raise DatabaseCatalogError(f"Table {table!r} does not exist in {path.name}")
        allowed_columns = {column.name for column in table_info.columns}
        selected = (
            tuple(columns)
            if columns is not None
            else tuple(column.name for column in table_info.columns)
        )
        invalid_selected = sorted(set(selected) - allowed_columns)
        if invalid_selected:
            raise DatabaseCatalogError(
                f"Unknown columns for {path.name}.{table}: {invalid_selected}"
            )
        if not selected:
            raise DatabaseCatalogError(f"At least one column must be selected from {path.name}.{table}")
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        filters = dict(where or {})
        invalid_filters = sorted(set(filters) - allowed_columns)
        if invalid_filters:
            raise DatabaseCatalogError(f"Unknown filter columns for {path.name}.{table}: {invalid_filters}")

        selection = ", ".join(quote_identifier(column) for column in selected)
        sql = f"SELECT {selection} FROM {quote_identifier(table)}"
        parameters: list[Any] = []
        if filters:
            clauses: list[str] = []
            for column, value in filters.items():
                quoted_column = quote_identifier(column)
                if value is None:
                    clauses.append(f"{quoted_column} IS NULL")
                else:
                    clauses.append(f"{quoted_column} = ?")
                    parameters.append(value)
            sql += " WHERE " + " AND ".join(clauses)
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(limit)
        try:
            with closing(self._connect_readonly(path)) as connection:
                return [dict(row) for row in connection.execute(sql, parameters)]
        except sqlite3.Error as exc:
            raise DatabaseCatalogError(f"Query failed for {path.name}.{table}: {exc}") from exc

    def validate_logical_links(self, links: Iterable[LogicalLink]) -> tuple[LinkValidation, ...]:
        results: list[LinkValidation] = []
        for link in links:
            try:
                source_metadata = self.inspect(link.source_database)
                target_metadata = self.inspect(link.target_database)
            except (FileNotFoundError, DatabaseCatalogError) as exc:
                results.append(LinkValidation(link, 0, (), str(exc)))
                continue
            source_table = source_metadata.get_table(link.source_table)
            target_table = target_metadata.get_table(link.target_table)
            if source_table is None or target_table is None:
                absent = []
                if source_table is None:
                    absent.append(f"{link.source_database}.{link.source_table}")
                if target_table is None:
                    absent.append(f"{link.target_database}.{link.target_table}")
                results.append(LinkValidation(link, 0, (), "Missing table(s): " + ", ".join(absent)))
                continue
            source_columns = {column.name for column in source_table.columns}
            target_columns = {column.name for column in target_table.columns}
            if link.source_column not in source_columns or link.target_column not in target_columns:
                results.append(
                    LinkValidation(
                        link,
                        0,
                        (),
                        f"Missing column: {link.source_database}.{link.source_table}.{link.source_column} "
                        f"or {link.target_database}.{link.target_table}.{link.target_column}",
                    )
                )
                continue
            source_values = self.fetch_rows(
                link.source_database,
                link.source_table,
                columns=(link.source_column,),
            )
            target_values = self.fetch_rows(
                link.target_database,
                link.target_table,
                columns=(link.target_column,),
            )
            target_set = {
                row[link.target_column]
                for row in target_values
                if row[link.target_column] is not None
            }
            values = {
                row[link.source_column]
                for row in source_values
                if row[link.source_column] is not None
            }
            unmatched = tuple(sorted(values - target_set, key=str))
            results.append(LinkValidation(link, len(values), unmatched))
        return tuple(results)
