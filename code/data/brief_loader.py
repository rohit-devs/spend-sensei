from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


CAMPAIGN_ID_PATTERN = re.compile(
    r"\bCampaign\s+ID\b[^\r\n`]*`([^`]+)`",
    flags=re.IGNORECASE,
)
SUPPORTED_BRIEF_SUFFIXES = {".md", ".txt"}


@dataclass(frozen=True)
class CampaignBrief:
    path: Path
    relative_path: str
    content: str
    campaign_ids: tuple[str, ...]


@dataclass(frozen=True)
class BriefCatalog:
    briefs: tuple[CampaignBrief, ...]
    by_campaign_id: dict[str, CampaignBrief]
    warnings: tuple[str, ...]

    def get(self, campaign_id: str) -> CampaignBrief | None:
        return self.by_campaign_id.get(campaign_id)


def load_briefs(directory: str | Path, *, relative_to: str | Path | None = None) -> BriefCatalog:
    root = Path(directory)
    if not root.is_dir():
        return BriefCatalog((), {}, (f"Campaign brief directory is missing: {root}",))
    base = Path(relative_to).resolve() if relative_to is not None else root.parent.resolve()
    discovered: list[CampaignBrief] = []
    warnings: list[str] = []
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        if path.suffix.lower() not in SUPPORTED_BRIEF_SUFFIXES:
            warnings.append(f"Unsupported campaign brief format: {path}")
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            warnings.append(f"Unable to read campaign brief {path}: {exc}")
            continue
        campaign_ids = tuple(dict.fromkeys(match.strip() for match in CAMPAIGN_ID_PATTERN.findall(content)))
        if not campaign_ids:
            warnings.append(f"Campaign brief has no recognized Campaign ID: {path}")
        elif len(campaign_ids) > 1:
            warnings.append(f"Campaign brief has multiple Campaign IDs and is ambiguous: {path}: {campaign_ids}")
        discovered.append(
            CampaignBrief(
                path=path,
                relative_path=path.resolve().relative_to(base).as_posix(),
                content=content,
                campaign_ids=campaign_ids,
            )
        )

    candidates: dict[str, list[CampaignBrief]] = {}
    for brief in discovered:
        if len(brief.campaign_ids) == 1:
            candidates.setdefault(brief.campaign_ids[0], []).append(brief)

    by_campaign_id: dict[str, CampaignBrief] = {}
    for campaign_id, matches in candidates.items():
        if len(matches) == 1:
            by_campaign_id[campaign_id] = matches[0]
        else:
            warnings.append(
                f"Campaign ID {campaign_id} maps to multiple briefs: "
                + ", ".join(item.relative_path for item in matches)
            )
    return BriefCatalog(tuple(discovered), by_campaign_id, tuple(warnings))
