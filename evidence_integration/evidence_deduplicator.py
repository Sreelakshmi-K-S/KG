
from __future__ import annotations

from collections import defaultdict

from .schemas import EvidenceItem


class EvidenceDeduplicator:
    """
    Removes duplicate evidence while preserving information
    about retrieval methods and evidence provenance.
    """

    @staticmethod
    def _normalize(value: str | None) -> str:
        return (value or "").strip().casefold()

    @classmethod
    def _relationship_key(
        cls,
        relationship,
    ) -> tuple:

        return (
            cls._normalize(relationship.source),
            cls._normalize(relationship.target),
            cls._normalize(relationship.relationship_type),
        )

    @classmethod
    def _evidence_key(
        cls,
        evidence: EvidenceItem,
    ) -> tuple:

        relationship_keys = tuple(
            cls._relationship_key(relationship)
            for relationship in evidence.path_relationships
        )

        return (
            cls._normalize(evidence.source_id)
            or cls._normalize(evidence.source_name),

            cls._normalize(evidence.target_id)
            or cls._normalize(evidence.target_name),

            relationship_keys,

            tuple(
                cls._normalize(node)
                for node in evidence.path_nodes
            ),
        )

    @staticmethod
    def _merge_validation(
        existing: dict,
        incoming: dict,
    ) -> dict:

        statuses = {
            existing.get("validation_status"),
            incoming.get("validation_status"),
        }

        # Preserve disagreement rather than silently choosing
        # one validation result.
        if len(statuses - {None}) > 1:
            return {
                **existing,
                "validation_status": "conflicting_validation",
                "validation_conflict": [
                    status
                    for status in statuses
                    if status is not None
                ],
            }

        return existing or incoming

    def deduplicate(
        self,
        evidence_items: list[EvidenceItem],
    ) -> list[EvidenceItem]:

        unique = {}

        for evidence in evidence_items:

            key = self._evidence_key(evidence)

            if key not in unique:
                unique[key] = evidence
                continue

            existing = unique[key]

            # Retain all methods that found this evidence.
            methods = existing.extra_fields.setdefault(
                "retrieval_methods",
                [existing.retrieval_method],
            )

            if evidence.retrieval_method not in methods:
                methods.append(evidence.retrieval_method)

            # Keep the highest ranking score.
            existing_score = existing.ranking.get(
                "total_score", 0
            )

            incoming_score = evidence.ranking.get(
                "total_score", 0
            )

            if incoming_score > existing_score:
                existing.ranking = evidence.ranking

            # Preserve the larger evidence count for matching
            # relationship entries, without adding counts from
            # potentially overlapping retrieval results.
            for old_rel, new_rel in zip(
                existing.path_relationships,
                evidence.path_relationships,
            ):

                old_rel.validation = self._merge_validation(
                    old_rel.validation,
                    new_rel.validation,
                )

                if old_rel.evidence_count is None:
                    old_rel.evidence_count = (
                        new_rel.evidence_count
                    )
                elif new_rel.evidence_count is not None:
                    old_rel.evidence_count = max(
                        old_rel.evidence_count,
                        new_rel.evidence_count,
                    )

        return list(unique.values())
