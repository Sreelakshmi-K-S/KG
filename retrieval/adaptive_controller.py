
from __future__ import annotations

from typing import Any

from retrieval.multi_hop import MultiHopRetriever
from retrieval.evidence_ranker import EvidenceRanker


class AdaptiveRetrievalController:
    """
    Adaptive graph retrieval with evidence ranking.

    1. Starts at the suggested traversal depth.
    2. Retrieves graph paths.
    3. Ranks paths using evidence, hop count,
       relationship validation and target relevance.
    4. Evaluates retrieval sufficiency.
    5. Expands traversal depth when necessary.

    Validation warnings do not automatically discard evidence.
    """

    VALIDATION_STATUSES = (
        "consistent",
        "dataset_observed_unverified",
        "potential_label_mismatch",
        "unknown",
    )

    def __init__(
        self,
        retriever: MultiHopRetriever,
        max_hops: int = 5,
        min_unique_targets: int = 5,
        min_evidence_count: int = 1,
        evidence_ranker: EvidenceRanker | None = None,
    ) -> None:

        if not 1 <= max_hops <= 5:
            raise ValueError("max_hops must be between 1 and 5")

        if min_unique_targets < 1:
            raise ValueError("min_unique_targets must be at least 1")

        if min_evidence_count < 0:
            raise ValueError("min_evidence_count cannot be negative")

        self.retriever = retriever
        self.max_hops = max_hops
        self.min_unique_targets = min_unique_targets
        self.min_evidence_count = min_evidence_count

        self.evidence_ranker = (
            evidence_ranker or EvidenceRanker()
        )

    @classmethod
    def _summarize_validation(
        cls,
        results: list[dict[str, Any]],
    ) -> dict[str, Any]:

        relationship_counts = {
            status: 0 for status in cls.VALIDATION_STATUSES
        }

        path_counts = {
            "consistent": 0,
            "dataset_observed_unverified": 0,
            "potential_label_mismatch": 0,
            "unknown": 0,
        }

        total_relationships = 0
        total_paths_with_relationships = 0

        for result in results:

            relationships = result.get(
                "path_relationships", []
            )

            if not relationships:
                continue

            total_paths_with_relationships += 1
            path_statuses = []

            for relationship in relationships:

                validation = relationship.get(
                    "validation"
                ) or {}

                status = validation.get(
                    "validation_status", "unknown"
                )

                if status not in relationship_counts:
                    status = "unknown"

                relationship_counts[status] += 1
                path_statuses.append(status)
                total_relationships += 1

            # Classify each path by its least certain relationship.
            if "potential_label_mismatch" in path_statuses:
                path_counts["potential_label_mismatch"] += 1

            elif "unknown" in path_statuses:
                path_counts["unknown"] += 1

            elif "dataset_observed_unverified" in path_statuses:
                path_counts["dataset_observed_unverified"] += 1

            else:
                path_counts["consistent"] += 1

        # Calculate relationship-level percentages.
        relationship_percentages = {
            status: (
                round(
                    count / total_relationships * 100,
                    2,
                )
                if total_relationships
                else 0.0
            )
            for status, count in relationship_counts.items()
        }

        # Calculate path-level percentages.
        path_percentages = {
            status: (
                round(
                    count / total_paths_with_relationships * 100,
                    2,
                )
                if total_paths_with_relationships
                else 0.0
            )
            for status, count in path_counts.items()
        }

        mismatch_count = relationship_counts[
            "potential_label_mismatch"
        ]

        mismatch_percentage = (
            relationship_percentages[
                "potential_label_mismatch"
            ]
        )

        return {
            "total_relationships_checked": total_relationships,

            "relationship_status_counts": relationship_counts,

            "relationship_status_percentages": (
                relationship_percentages
            ),

            "relationship_mismatch_percentage": (
                mismatch_percentage
            ),

            "paths_with_relationships": (
                total_paths_with_relationships
            ),

            "path_validation_counts": path_counts,

            "path_validation_percentages": (
                path_percentages
            ),
        }

    @staticmethod
    def _evaluate_results(
        results: list[dict[str, Any]],
        target_types: list[str],
        min_unique_targets: int,
        min_evidence_count: int,
    ) -> dict[str, Any]:

        relevant_results = []

        for result in results:

            labels = result.get("target_labels", [])

            type_matches = (
                not target_types
                or any(label in target_types for label in labels)
            )

            relationships = result.get(
                "path_relationships", []
            )

            evidence_values = [
                relationship.get("evidence_count")
                for relationship in relationships
            ]

            valid_evidence = all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and value >= min_evidence_count
                for value in evidence_values
            )

            if type_matches and valid_evidence:
                relevant_results.append(result)

        unique_targets = {
            result.get("target_id")
            for result in relevant_results
            if result.get("target_id") is not None
        }

        sufficient = (
            len(unique_targets) >= min_unique_targets
        )

        validation_summary = (
            AdaptiveRetrievalController._summarize_validation(
                relevant_results
            )
        )

        scores = [
            result["ranking"]["total_score"]
            for result in relevant_results
            if "ranking" in result
        ]

        ranking_summary = {
            "ranked_path_count": len(scores),

            "average_ranking_score": (
                round(sum(scores) / len(scores), 2)
                if scores else 0.0
            ),

            "highest_ranking_score": (
                round(max(scores), 2)
                if scores else 0.0
            ),
        }

        return {
            "sufficient": sufficient,
            "relevant_path_count": len(relevant_results),
            "unique_target_count": len(unique_targets),
            "minimum_required_targets": min_unique_targets,
            "relevant_results": relevant_results,
            "validation_summary": validation_summary,
            "ranking_summary": ranking_summary,
        }

    def retrieve(
        self,
        retrieval_requirements: dict[str, Any],
    ) -> dict[str, Any]:

        suggested_hops = retrieval_requirements.get(
            "suggested_max_hops", 1
        )

        if (
            not isinstance(suggested_hops, int)
            or isinstance(suggested_hops, bool)
        ):
            raise ValueError(
                "suggested_max_hops must be an integer"
            )

        initial_hops = max(
            1,
            min(suggested_hops, self.max_hops),
        )

        current_hops = initial_hops

        target_types = retrieval_requirements.get(
            "target_entity_types", []
        )

        execution_history = []

        final_result = None
        final_evaluation = None

        while current_hops <= self.max_hops:

            result = self.retriever.retrieve(
                retrieval_requirements,
                max_hops=current_hops,
            )

            ranked_results = self.evidence_ranker.rank_results(
                results=result.get("results", []),
                target_entity_types=target_types,
            )

            evaluation = self._evaluate_results(
                results=ranked_results,
                target_types=target_types,
                min_unique_targets=self.min_unique_targets,
                min_evidence_count=self.min_evidence_count,
            )

            execution_history.append({
                "hop_count": current_hops,

                "total_paths": result.get(
                    "total_results", 0
                ),

                "relevant_path_count": evaluation[
                    "relevant_path_count"
                ],

                "unique_target_count": evaluation[
                    "unique_target_count"
                ],

                "sufficient": evaluation["sufficient"],

                "ranking_summary": evaluation[
                    "ranking_summary"
                ],

                "validation_summary": evaluation[
                    "validation_summary"
                ],
            })

            final_result = result
            final_evaluation = evaluation

            if evaluation["sufficient"]:
                break

            current_hops += 1

        if final_result is None or final_evaluation is None:
            return {
                "status": "no_results",
                "retrieval_method": "adaptive_ranked_multi_hop",
                "execution_history": execution_history,
                "results": [],
                "total_results": 0,
                "validation_summary": self._summarize_validation([]),
            }

        selected_results = final_evaluation[
            "relevant_results"
        ]

        return {
            "status": (
                "success"
                if selected_results
                else "insufficient_results"
            ),

            "retrieval_method": "adaptive_ranked_multi_hop",

            "initial_hop_count": initial_hops,

            "final_hop_count": final_result["max_hops"],

            "maximum_hops_allowed": self.max_hops,

            "stopping_reason": (
                "sufficient_unique_targets_found"
                if final_evaluation["sufficient"]
                else "maximum_hop_limit_reached"
            ),

            "minimum_unique_targets_required": (
                self.min_unique_targets
            ),

            "minimum_evidence_count_required": (
                self.min_evidence_count
            ),

            "execution_history": execution_history,

            "total_results": len(selected_results),

            "unique_target_count": final_evaluation[
                "unique_target_count"
            ],

            "ranking_summary": final_evaluation[
                "ranking_summary"
            ],

            "validation_summary": final_evaluation[
                "validation_summary"
            ],

            "results": selected_results,
        }
