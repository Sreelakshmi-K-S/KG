from __future__ import annotations

import math
from typing import Any


class EvidenceRanker:
    """Ranks retrieved biomedical graph paths."""

    VALIDATION_SCORES = {
        "consistent": 100.0,
        "dataset_observed_unverified": 75.0,
        "potential_label_mismatch": 40.0,
    }

    def __init__(
        self,
        evidence_weight: float = 0.40,
        hop_weight: float = 0.20,
        validation_weight: float = 0.20,
        relevance_weight: float = 0.20,
    ) -> None:

        weights = [
            evidence_weight,
            hop_weight,
            validation_weight,
            relevance_weight,
        ]

        if any(weight < 0 for weight in weights):
            raise ValueError("Ranking weights cannot be negative.")

        if not math.isclose(sum(weights), 1.0, abs_tol=1e-9):
            raise ValueError("Ranking weights must sum to 1.0.")

        self.evidence_weight = evidence_weight
        self.hop_weight = hop_weight
        self.validation_weight = validation_weight
        self.relevance_weight = relevance_weight

    @staticmethod
    def _get_relationships(
        result: dict[str, Any],
    ) -> list[dict[str, Any]]:

        relationships = result.get("path_relationships")

        if relationships is None:
            relationships = result.get("relationships", [])

        return relationships if isinstance(relationships, list) else []

    @staticmethod
    def _evidence_score(
        relationships: list[dict[str, Any]],
    ) -> float:

        if not relationships:
            return 0.0

        counts = [
            max(0, int(rel.get("evidence_count", 0) or 0))
            for rel in relationships
        ]

        average_count = sum(counts) / len(counts)

        return min(
            100.0,
            (math.log1p(average_count) / math.log1p(100)) * 100,
        )

    @staticmethod
    def _hop_score(result: dict[str, Any]) -> float:

        hops = max(1, int(result.get("hop_count", 1) or 1))

        return 100.0 / hops

    @classmethod
    def _validation_score(
        cls,
        relationships: list[dict[str, Any]],
    ) -> float:

        if not relationships:
            return 50.0

        scores = []

        for relationship in relationships:
            validation = relationship.get("validation") or {}
            status = validation.get("validation_status", "unknown")

            scores.append(
                cls.VALIDATION_SCORES.get(status, 50.0)
            )

        return sum(scores) / len(scores)

    @staticmethod
    def _relevance_score(
        result: dict[str, Any],
        target_entity_types: list[str] | None,
    ) -> float:

        if not target_entity_types:
            return 50.0

        target_labels = set(result.get("target_labels", []))

        if target_labels.intersection(target_entity_types):
            return 100.0

        return 0.0

    def rank_results(
        self,
        results: list[dict[str, Any]],
        target_entity_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:

        ranked_results = []

        for result in results:
            relationships = self._get_relationships(result)

            evidence = self._evidence_score(relationships)
            hops = self._hop_score(result)
            validation = self._validation_score(relationships)
            relevance = self._relevance_score(
                result,
                target_entity_types,
            )

            total_score = (
                evidence * self.evidence_weight
                + hops * self.hop_weight
                + validation * self.validation_weight
                + relevance * self.relevance_weight
            )

            ranked_result = dict(result)

            ranked_result["ranking"] = {
                "total_score": round(total_score, 2),
                "evidence_score": round(evidence, 2),
                "hop_score": round(hops, 2),
                "validation_score": round(validation, 2),
                "relevance_score": round(relevance, 2),
            }

            ranked_results.append(ranked_result)

        ranked_results.sort(
            key=lambda item: item["ranking"]["total_score"],
            reverse=True,
        )

        for position, result in enumerate(ranked_results, start=1):
            result["ranking"]["rank"] = position

        return ranked_results
