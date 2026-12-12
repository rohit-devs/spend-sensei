from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MediaAsset:
    relative_path: str
    extension: str
    size_bytes: int
    media_type: str


@dataclass(frozen=True)
class MediaCatalog:
    assets: tuple[MediaAsset, ...]
    referenced_paths: tuple[str, ...]
    missing_references: tuple[str, ...]
    unreferenced_assets: tuple[str, ...]
    warnings: tuple[str, ...]


def build_media_catalog(
    media_root: str | Path,
    *,
    dataset_root: str | Path,
    referenced_paths: list[str] | tuple[str, ...] = (),
) -> MediaCatalog:
    root = Path(media_root)
    dataset = Path(dataset_root).resolve()
    warnings: list[str] = []
    assets: list[MediaAsset] = []
    asset_paths: set[str] = set()
    if not root.is_dir():
        warnings.append(f"Media directory is missing: {root}")
    else:
        for path in sorted(item for item in root.rglob("*") if item.is_file()):
            try:
                relative = path.resolve().relative_to(dataset).as_posix()
            except ValueError:
                warnings.append(f"Media file is outside the dataset root: {path}")
                continue
            try:
                size_bytes = path.stat().st_size
            except OSError as exc:
                warnings.append(f"Unable to inspect media asset {path}: {exc}")
                continue
            mime_type, _ = mimetypes.guess_type(path.name)
            if mime_type and mime_type.startswith("image/"):
                media_type = "image"
            elif mime_type and mime_type.startswith("video/"):
                media_type = "video"
            else:
                media_type = "other"
            asset_paths.add(relative)
            assets.append(
                MediaAsset(
                    relative_path=relative,
                    extension=path.suffix.lower(),
                    size_bytes=size_bytes,
                    media_type=media_type,
                )
            )

    expanded_references = {
        line.replace("\\", "/").strip()
        for reference in referenced_paths
        for line in reference.splitlines()
        if line.strip()
    }
    refs = tuple(sorted(expanded_references))
    missing: list[str] = []
    for reference in refs:
        resolved = (dataset / reference).resolve()
        try:
            resolved.relative_to(dataset)
        except ValueError:
            missing.append(reference)
            warnings.append(f"Ad media reference escapes dataset root: {reference}")
            continue
        if not resolved.is_file():
            missing.append(reference)
            warnings.append(f"Referenced media asset does not exist: {reference}")
    unreferenced = sorted(asset_paths - set(refs))
    return MediaCatalog(
        tuple(assets),
        refs,
        tuple(missing),
        tuple(unreferenced),
        tuple(warnings),
    )
