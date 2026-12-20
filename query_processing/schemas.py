from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class EntityMention:
    text: str
    label: str
    start: int | None = None
    end: int | None = None
    confidence: float | None = None
    canonical_name: str | None = None
    canonical_id: str | None = None
    linking_status: str = "unresolved"
    candidates: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class IntentResult:
    intent: str
    confidence: float
    method: str
    matched_pattern: str | None = None


@dataclass
class ComplexityResult:
    level: str
    suggested_max_hops: int
    reasons: list[str] = field(default_factory=list)
    requires_graph_assessment: bool = True


@dataclass
class BiomedicalQuery:
    original_question: str
    normalized_question: str
    entities: list[EntityMention]
    intent: IntentResult
    complexity: ComplexityResult
    retrieval_requirements: dict[str, Any]
    graph_resolution_status: str = "not_connected"
    warnings: list[str] = field(default_factory=list)
    pipeline_version: str = "0.1.0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
