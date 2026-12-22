
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class EvidenceRelationship:
    """Represents one relationship in a retrieved evidence path."""

    source: str
    target: str
    relationship_type: str

    evidence_count: int | None = None
    direction: str | None = None

    validation: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> EvidenceRelationship:

        return cls(
            source=data.get("source", ""),
            target=data.get("target", ""),
            relationship_type=data.get(
                "relationship_type", ""
            ),
            evidence_count=data.get("evidence_count"),
            direction=data.get("direction"),
            validation=data.get("validation", {}),
        )


@dataclass
class EvidenceItem:
    """Standard representation of one retrieved evidence item."""

    source_id: str | None
    source_name: str
    source_labels: list[str]

    target_id: str | None
    target_name: str
    target_labels: list[str]

    hop_count: int

    path_nodes: list[str]
    path_relationships: list[EvidenceRelationship]

    retrieval_method: str

    ranking: dict[str, Any] = field(default_factory=dict)

    semantic_similarity: float | None = None

    extra_fields: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> EvidenceItem:

        known_fields = {
            "source_id",
            "source_name",
            "source_labels",
            "target_id",
            "target_name",
            "target_labels",
            "hop_count",
            "path_nodes",
            "path_relationships",
            "retrieval_method",
            "ranking",
            "semantic_similarity",
        }

        relationships = [
            EvidenceRelationship.from_dict(item)
            for item in data.get("path_relationships", [])
        ]

        return cls(
            source_id=data.get("source_id"),
            source_name=data.get("source_name", ""),
            source_labels=data.get("source_labels", []),

            target_id=data.get("target_id"),
            target_name=data.get("target_name", ""),
            target_labels=data.get("target_labels", []),

            hop_count=data.get("hop_count", 1),

            path_nodes=data.get("path_nodes", []),
            path_relationships=relationships,

            retrieval_method=data.get(
                "retrieval_method", "unknown"
            ),

            ranking=data.get("ranking", {}),

            semantic_similarity=data.get(
                "semantic_similarity"
            ),

            extra_fields={
                key: value
                for key, value in data.items()
                if key not in known_fields
            },
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert the evidence object back into a dictionary."""

        result = {
            "source_id": self.source_id,
            "source_name": self.source_name,
            "source_labels": self.source_labels,

            "target_id": self.target_id,
            "target_name": self.target_name,
            "target_labels": self.target_labels,

            "hop_count": self.hop_count,

            "path_nodes": self.path_nodes,

            "path_relationships": [
                asdict(item)
                for item in self.path_relationships
            ],

            "retrieval_method": self.retrieval_method,

            "ranking": self.ranking,

            "semantic_similarity": self.semantic_similarity,
        }

        result.update(self.extra_fields)

        return result
