from __future__ import annotations

import argparse
import logging
from pathlib import Path

from code.config import ProjectPaths
from code.data.catalog import DataCatalog


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect source data and build the read-only data catalog."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    catalog_parser = subparsers.add_parser(
        "catalog", help="validate and summarize dataset inputs"
    )
    catalog_parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="project root (defaults to the repository containing this module)",
    )
    catalog_parser.add_argument(
        "--write-reports",
        action="store_true",
        help="write docs/DATA_CATALOG.md and docs/DATA_QUALITY_REPORT.md",
    )
    return parser


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = build_parser().parse_args()
    paths = ProjectPaths.from_root(args.root)
    catalog = DataCatalog(paths)
    if args.write_reports:
        for report in catalog.write_reports():
            print(f"Wrote {report.relative_to(paths.root).as_posix()}")
    print(catalog.to_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())