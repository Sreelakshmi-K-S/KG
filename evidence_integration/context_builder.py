
from __future__ import annotations

from typing import Any

from .evidence_organizer import EvidenceOrganizer
from .schemas import EvidenceItem


class ContextBuilder:
    """
    Constructs structured biomedical evidence context
    from retrieved and deduplicated evidence.
    """

    def __init__(
        self,
        max_evidence_items: int = 100,
    ) -> None:

        if max_evidence_items <= 0:
            raise ValueError(
                "max_evidence_items must be greater than zero."
            )

        self.max_evidence_items = max_evidence_items
        self.organizer = EvidenceOrganizer()

    def _format_evidence(
        self,
        evidence: EvidenceItem,
    ) -> dict[str, Any]:

        relationships = []

        for relationship in evidence.path_relationships:

            relationships.append({
                "source": relationship.source,
                "target": relationship.target,
                "relationship_type": (
                    relationship.relationship_type
                ),
                "evidence_count": relationship.evidence_count,
                "direction": relationship.direction,
                "validation": relationship.validation,
            })

        return {
            "source": {
                "id": evidence.source_id,
                "name": evidence.source_name,
                "labels": evidence.source_labels,
            },

            "target": {
                "id": evidence.target_id,
                "name": evidence.target_name,
                "labels": evidence.target_labels,
            },

            "hop_count": evidence.hop_count,

            "path_nodes": evidence.path_nodes,

            "relationships": relationships,

            "retrieval_method": evidence.retrieval_method,

            "retrieval_methods": evidence.extra_fields.get(
                "retrieval_methods",
                [evidence.retrieval_method],
            ),

            "ranking": evidence.ranking,

            "semantic_similarity": evidence.semantic_similarity,
        }

    def build(
        self,
        question: str,
        evidence_items: list[EvidenceItem],
        retrieval_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        # Sort by ranking score, highest first.
        ranked_evidence = sorted(
            evidence_items,
            key=lambda item: item.ranking.get(
                "total_score", 0
            ),
            reverse=True,
        )

        # Limit context size.
        selected_evidence = ranked_evidence[
            :self.max_evidence_items
        ]

        organized = self.organizer.organize(
            selected_evidence
        )

        formatted_evidence = [
            self._format_evidence(item)
            for item in selected_evidence
        ]

        return {
            "original_question": question,

            "context_type": "biomedical_graph_evidence",

            "total_available_evidence": len(evidence_items),

            "included_evidence_count": len(
                selected_evidence
            ),

            "evidence_truncated": (
                len(evidence_items) > len(selected_evidence)
            ),

            "evidence": formatted_evidence,

            "evidence_organization": {
                "total_evidence": organized["total_evidence"],
                "unique_targets": organized["unique_targets"],
                "validation_counts": {
                    status: len(items)
                    for status, items
                    in organized["validation_groups"].items()
                },
                "retrieval_method_counts": {
                    method: len(items)
                    for method, items
                    in organized["retrieval_groups"].items()
                },
            },

            "retrieval_metadata": retrieval_metadata or {},

            "instructions_for_answer_generation": [
                "Use only the supplied evidence to support factual claims.",
                "Do not treat dataset-observed-unverified relationships as confirmed facts.",
                "Distinguish relationship evidence from semantic similarity.",
                "Do not invent biomedical relationships.",
                "Mention when the available evidence is insufficient.",
            ],
        }
