from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Post:
    source: str
    query: str
    title: str
    community: str
    url: str
    text: str = ""
    score: int = 0
    comments: int = 0
    created_utc: float | None = None

    def content(self) -> str:
        return f"{self.title}\n{self.text}".strip()


@dataclass(frozen=True)
class PainSignal:
    pain_cluster: str
    intent: str
    exact_phrase: str
    canonical_phrase: str
    source: str
    community: str
    persona: str
    tool: str
    query: str
    engagement: float
    confidence_score: float
    link: str
    evidence_title: str


@dataclass(frozen=True)
class QueryReport:
    query: str
    results: int
    pain_signals: int
    communities: str
    keep: bool
    quality_score: float
    precision_estimate: float
    avg_confidence: float
    reason: str


@dataclass
class DiscoveryRun:
    posts: list[Post] = field(default_factory=list)
    pain_signals: list[PainSignal] = field(default_factory=list)
    query_reports: list[QueryReport] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "posts": [asdict(p) for p in self.posts],
            "pain_signals": [asdict(s) for s in self.pain_signals],
            "query_reports": [asdict(q) for q in self.query_reports],
            "metadata": self.metadata,
        }
