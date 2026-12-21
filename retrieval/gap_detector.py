
from __future__ import annotations

from typing import Any


class RetrievalGapDetector:
    """
    Identifies gaps in biomedical graph retrieval results.

    Detects:
    - Insufficient unique target entities
    - Insufficient evidence
    - Missing relationship information
    - Potential relationship-label mismatches
    - Dataset-observed but unverified combinations

    Validation warnings are reported separately and do not
    automatically mean biomedical evidence is incorrect.
    """

    def __init__(
        self,
        min_unique_targets: int = 5,
        min_evidence_count: int = 1,
    ) -> None:

        if min_unique_targets < 1:
            raise ValueError(
                "min_unique_targets must be at least 1"
            )

        if min_evidence_count < 0:
            raise ValueError(
                "min_evidence_count cannot be negative"
            )

        self.min_unique_targets = min_unique_targets
        self.min_evidence_count = min_evidence_count

    def detect_gaps(
        self,
        results: list[dict[str, Any]],
        target_entity_types: list[str] | None = None,
    ) -> dict[str, Any]:

        if not isinstance(results, list):
            raise ValueError("results must be a list")

        target_entity_types = target_entity_types or []

        unique_targets = set()

        insufficient_evidence_paths = 0
        missing_relationship_paths = 0
        mismatch_relationships = 0
        unverified_relationships = 0
        consistent_relationships = 0

        total_relationships = 0
        relevant_path_count = 0

        for result in results:

            target_labels = result.get("target_labels", [])

            if target_entity_types and not any(
                label in target_entity_types
                for label in target_labels
            ):
                continue

            relevant_path_count += 1

            target_id = result.get("target_id")

            if target_id is not None:
                unique_targets.add(target_id)

            relationships = result.get(
                "path_relationships", []
            )

            if not relationships:
                missing_relationship_paths += 1
                insufficient_evidence_paths += 1
                continue

            path_has_insufficient_evidence = False

            for relationship in relationships:

                total_relationships += 1

                evidence_count = relationship.get(
                    "evidence_count"
                )

                if (
                    not isinstance(evidence_count, (int, float))
                    or isinstance(evidence_count, bool)
                    or evidence_count < self.min_evidence_count
                ):
                    path_has_insufficient_evidence = True

                validation = relationship.get(
                    "validation", {}
                )

                validation_status = validation.get(
                    "validation_status"
                )

                if validation_status == "consistent":
                    consistent_relationships += 1

                elif validation_status == "dataset_observed_unverified":
                    unverified_relationships += 1

                elif validation_status == "potential_label_mismatch":
                    mismatch_relationships += 1

            if path_has_insufficient_evidence:
                insufficient_evidence_paths += 1

        unique_target_count = len(unique_targets)

        gaps = []

        if unique_target_count < self.min_unique_targets:
            gaps.append({
                "gap_type": "insufficient_unique_targets",
                "description": (
                    "Retrieved target entities are below "
                    "the required minimum."
                ),
                "observed": unique_target_count,
                "required": self.min_unique_targets,
                "recommended_action": "expand_graph_search",
            })

        if insufficient_evidence_paths:
            gaps.append({
                "gap_type": "insufficient_evidence",
                "description": (
                    "Some paths have missing or insufficient "
                    "evidence counts."
                ),
                "affected_paths": insufficient_evidence_paths,
                "recommended_action": "seek_additional_evidence",
            })

        if missing_relationship_paths:
            gaps.append({
                "gap_type": "missing_relationship_information",
                "description": (
                    "Some retrieved paths do not contain "
                    "relationship information."
                ),
                "affected_paths": missing_relationship_paths,
                "recommended_action": "inspect_retrieval_data",
            })

        if mismatch_relationships:
            gaps.append({
                "gap_type": "relationship_validation_warning",
                "description": (
                    "Some relationship endpoint combinations "
                    "were not found in the observed dataset schema."
                ),
                "affected_relationships": mismatch_relationships,
                "recommended_action": "review_relationship_annotations",
            })

        if unverified_relationships:
            gaps.append({
                "gap_type": "dataset_observed_unverified",
                "description": (
                    "Some relationship endpoint combinations "
                    "occur in the original dataset but are outside "
                    "the strict expected structural rules."
                ),
                "affected_relationships": unverified_relationships,
                "recommended_action": "review_relationship_schema",
            })

        return {
            "status": (
                "gaps_detected"
                if gaps
                else "sufficient"
            ),
            "relevant_path_count": relevant_path_count,
            "unique_target_count": unique_target_count,
            "minimum_required_targets": self.min_unique_targets,
            "total_relationships_checked": total_relationships,
            "consistent_relationship_count": consistent_relationships,
            "dataset_observed_unverified_count": unverified_relationships,
            "insufficient_evidence_paths": insufficient_evidence_paths,
            "missing_relationship_paths": missing_relationship_paths,
            "potential_label_mismatch_count": mismatch_relationships,
            "gaps": gaps,
            "requires_further_retrieval": (
                unique_target_count < self.min_unique_targets
            ),
        }
