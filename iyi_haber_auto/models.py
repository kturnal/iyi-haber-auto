from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_EDIT = "needs_edit"
    DRAFTED = "drafted"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


@dataclass(frozen=True)
class SourceConfig:
    id: str
    name: str
    country: str
    language: str
    category: str
    feed_url: str
    homepage_url: str
    credibility_notes: str
    extraction_strategy: str = "rss_then_html"
    enabled: bool = True
    priority: int = 50


@dataclass
class ArticleInput:
    source: SourceConfig
    original_url: str
    canonical_url: str
    title: str
    summary: str = ""
    body: str = ""
    published_at: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoreResult:
    final_score: float
    breakdown: dict[str, float]
    hard_reject: bool
    rejection_reason: str | None
    rationale: str


@dataclass
class DraftResult:
    summary: str
    hook: str
    caption: str
    hashtags: list[str]
    category_label: str
    visual_brief: str
    source_attribution: str
    quality_checks: dict[str, bool]
    editable_text: str


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()
