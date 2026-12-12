from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectPaths:
    root: Path

    @classmethod
    def from_root(cls, root: str | Path | None = None) -> "ProjectPaths":
        resolved_root = Path(root).resolve() if root is not None else Path(__file__).resolve().parents[1]
        return cls(root=resolved_root)

    @property
    def dataset(self) -> Path:
        return self.root / "dataset"

    @property
    def scored_requests(self) -> Path:
        return self.dataset / "marketing_requests.csv"

    @property
    def sample_requests(self) -> Path:
        return self.dataset / "sample_marketing_requests.csv"

    @property
    def sample_output(self) -> Path:
        return self.dataset / "sample_output.csv"

    @property
    def briefs(self) -> Path:
        return self.dataset / "campaign_briefs"

    @property
    def media(self) -> Path:
        return self.dataset / "media"

    @property
    def docs(self) -> Path:
        return self.root / "docs"
