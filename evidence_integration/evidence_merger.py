
from __future__ import annotations

from typing import Any

from .schemas import EvidenceItem


class EvidenceMerger:
    """
    Combines evidence from one or more retrieval executions
    into a common collection of EvidenceItem objects.
    """

    def merge(
        self,
        retrieval_outputs: list[dict[str, Any]],
    ) -> list[EvidenceItem]:

        merged_evidence: list[EvidenceItem] = []

        for output in retrieval_outputs:

            if not isinstance(output, dict):
                continue

            results = output.get("results", [])

            if not isinstance(results, list):
                continue

            retrieval_method = output.get(
                "retrieval_method",
                "unknown",
            )

            for result in results:

                if not isinstance(result, dict):
                    continue

                evidence_data = dict(result)

                # Preserve the strategy used by the execution.
                if not evidence_data.get("retrieval_method"):
                    evidence_data["retrieval_method"] = (
                        retrieval_method
                    )

                try:
                    evidence = EvidenceItem.from_dict(
                        evidence_data
                    )

                    merged_evidence.append(evidence)

                except (TypeError, ValueError, AttributeError):
                    continue

        return merged_evidence

    def merge_single(
        self,
        retrieval_output: dict[str, Any],
    ) -> list[EvidenceItem]:
        """Merge evidence from a single retrieval execution."""

        return self.merge([retrieval_output])
