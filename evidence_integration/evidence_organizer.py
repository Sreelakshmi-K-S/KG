
from __future__ import annotations

from collections import defaultdict
from typing import Any

from .schemas import EvidenceItem


class EvidenceOrganizer:
    """
    Organises evidence into meaningful groups while preserving
    the original evidence objects and their provenance.
    """

    def organize(
        self,
        evidence_items: list[EvidenceItem],
    ) -> dict[str, Any]:

        validation_groups = defaultdict(list)
        target_groups = defaultdict(list)
        retrieval_groups = defaultdict(list)

        for evidence in evidence_items:

            statuses = []

            for relationship in evidence.path_relationships:
                status = relationship.validation.get(
                    "validation_status",
                    "unknown",
                )
                statuses.append(status)

            if not statuses:
                statuses = ["unknown"]

            for status in set(statuses):
                validation_groups[status].append(evidence)

            target_groups[
                evidence.target_name.casefold().strip()
            ].append(evidence)

            methods = evidence.extra_fields.get(
                "retrieval_methods",
                [evidence.retrieval_method],
            )

            for method in methods:
                retrieval_groups[method].append(evidence)

        return {
            "total_evidence": len(evidence_items),

            "validation_groups": dict(validation_groups),

            "target_groups": dict(target_groups),

            "retrieval_groups": dict(retrieval_groups),

            "unique_targets": len(target_groups),
        }
