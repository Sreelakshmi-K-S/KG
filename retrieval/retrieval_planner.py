
from __future__ import annotations

from typing import Any


class RetrievalPlanner:
    """Plans single-hop, multi-hop, semantic and hybrid retrieval."""

    SEMANTIC_CUES = (
        "similar",
        "similarity",
        "related concepts",
        "related mechanisms",
        "meaning",
        "semantically",
        "molecular mechanism",
        "biological mechanism",
        "pathway mechanism",
        "underlying mechanism",
    )

    MULTI_HOP_CUES = (
        "through",
        "via",
        "target genes",
        "target proteins",
        "drugs targeting",
        "pathways involved",
        "indirectly",
        "two hop",
        "two-hop",
        "multi hop",
        "multi-hop",
        "three hop",
        "three-hop",
        "downstream of",
        "upstream of",
    )

    HYBRID_CUES = (
        "similar pathways",
        "related pathways",
        "similar genes",
        "related genes",
        "mechanisms and targets",
        "potential targets",
        "potential treatments",
        "find drugs",
    )

    def __init__(
        self,
        max_hops: int = 5,
        default_hops: int = 1,
        semantic_available: bool = True,
        graph_available: bool = True,
        minimum_intent_confidence: float = 0.60,
    ) -> None:

        if not 1 <= max_hops <= 5:
            raise ValueError("max_hops must be between 1 and 5")

        if not 1 <= default_hops <= max_hops:
            raise ValueError("default_hops must be within max_hops")

        if not 0 <= minimum_intent_confidence <= 1:
            raise ValueError("Invalid minimum intent confidence")

        self.max_hops = max_hops
        self.default_hops = default_hops
        self.semantic_available = semantic_available
        self.graph_available = graph_available
        self.minimum_intent_confidence = minimum_intent_confidence

    @staticmethod
    def _get_value(obj: Any, key: str, default: Any = None) -> Any:
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    @staticmethod
    def _contains_cue(question: str, cues: tuple[str, ...]) -> bool:
        question = question.casefold()
        return any(cue in question for cue in cues)

    def create_plan(
        self,
        retrieval_requirements: dict[str, Any] | Any,
        intent: Any = None,
        complexity: Any = None,
        question: str | None = None,
    ) -> dict[str, Any]:

        if not isinstance(retrieval_requirements, dict):
            query_object = retrieval_requirements

            requirements = self._get_value(
                query_object, "retrieval_requirements", {}
            )

            if intent is None:
                intent = self._get_value(query_object, "intent")

            if complexity is None:
                complexity = self._get_value(query_object, "complexity")

            if question is None:
                question = self._get_value(
                    query_object, "normalized_question", ""
                )

            retrieval_requirements = requirements

        if not isinstance(retrieval_requirements, dict):
            raise ValueError("retrieval_requirements must be a dictionary")

        source_entities = retrieval_requirements.get(
            "source_entities", []
        )

        target_types = retrieval_requirements.get(
            "target_entity_types", []
        )

        if not isinstance(source_entities, list):
            raise ValueError("source_entities must be a list")

        if not isinstance(target_types, list):
            raise ValueError("target_entity_types must be a list")

        question = question or ""

        suggested_hops = self._get_value(
            complexity,
            "suggested_max_hops",
            retrieval_requirements.get(
                "suggested_max_hops", self.default_hops
            ),
        )

        if (
            not isinstance(suggested_hops, int)
            or isinstance(suggested_hops, bool)
        ):
            raise ValueError("suggested_max_hops must be an integer")

        complexity_level = str(
            self._get_value(complexity, "level", "unknown")
        ).lower()

        complexity_reasons = self._get_value(
            complexity, "reasons", []
        )

        intent_name = str(
            self._get_value(intent, "intent", "unknown")
        ).lower()

        intent_confidence = self._get_value(
            intent, "confidence", 0.0
        )

        if (
            not isinstance(intent_confidence, (int, float))
            or isinstance(intent_confidence, bool)
            or not 0 <= intent_confidence <= 1
        ):
            raise ValueError("Intent confidence must be between 0 and 1")

        if not isinstance(complexity_reasons, list):
            complexity_reasons = []

        semantic_cue_found = (
            self._contains_cue(question, self.SEMANTIC_CUES)
            or self._contains_cue(question, self.HYBRID_CUES)
        )

        semantic_intent = any(
            cue in intent_name
            for cue in ("semantic", "similarity", "mechanism")
        )

        semantic_requested = (
            semantic_cue_found
            or (
                semantic_intent
                and intent_confidence >= self.minimum_intent_confidence
            )
        )

        multi_hop_requested = (
            suggested_hops >= 2
            or complexity_level in ("high", "complex")
            or self._contains_cue(question, self.MULTI_HOP_CUES)
            or "multi" in intent_name
        )

        if semantic_requested and self.graph_available:
            strategy = "hybrid"

        elif semantic_requested:
            strategy = "semantic"

        elif multi_hop_requested:
            strategy = "multi_hop"

        else:
            strategy = "single_hop"

        initial_hops = max(
            1, min(suggested_hops, self.max_hops)
        )

        if strategy == "single_hop":
            initial_hops = 1

        elif strategy in ("multi_hop", "hybrid"):
            initial_hops = min(
                max(2, initial_hops), self.max_hops
            )

        executable = (
            self.graph_available
            if strategy in ("single_hop", "multi_hop")
            else (
                self.semantic_available
                if strategy == "semantic"
                else self.semantic_available and self.graph_available
            )
        )

        missing_components = []

        if strategy in ("semantic", "hybrid"):
            if not self.semantic_available:
                missing_components.append("semantic_retriever")

        if strategy in ("single_hop", "multi_hop", "hybrid"):
            if not self.graph_available:
                missing_components.append("graph_retriever")

        if not source_entities:
            return {
                "status": "invalid_plan",
                "reason": "No source entities available.",
                "strategy": None,
                "initial_hops": 0,
                "maximum_hops": self.max_hops,
                "allow_adaptive_expansion": False,
            }

        # Semantic retrieval can search all available entity types.
        # Graph retrieval still requires an explicit target type.
        if not target_types:
            if strategy == "semantic":
                target_types = ["Gene", "Drug", "Disease", "Target"]

            elif strategy == "hybrid":
                target_types = ["Gene", "Drug", "Disease", "Target"]

            else:
                return {
                    "status": "invalid_plan",
                    "reason": "No target entity types available.",
                    "strategy": None,
                    "initial_hops": 0,
                    "maximum_hops": self.max_hops,
                    "allow_adaptive_expansion": False,
                }

        return {
            "status": "success",
            "strategy": strategy,
            "executable": executable,
            "missing_components": missing_components,
            "source_entities": source_entities,
            "target_entity_types": target_types,
            "initial_hops": initial_hops,
            "maximum_hops": self.max_hops,
            "intent": intent_name,
            "intent_confidence": intent_confidence,
            "complexity_level": complexity_level,
            "complexity_reasons": complexity_reasons,
            "semantic_retrieval_required": semantic_requested,
            "graph_retrieval_required": strategy != "semantic",
            "allow_adaptive_expansion": strategy in (
                "single_hop", "multi_hop", "hybrid"
            ),
            "planning_reason": (
                f"Selected {strategy} retrieval based on "
                "query intent, complexity and semantic requirements."
            ),
        }


if __name__ == "__main__":
    planner = RetrievalPlanner()

    requirements = {
        "source_entities": ["gastric carcinoma"],
        "target_entity_types": ["Gene"],
        "suggested_max_hops": 1,
    }

    plan = planner.create_plan(
        requirements,
        {"intent": "gene_association", "confidence": 0.9},
        {"level": "low", "suggested_max_hops": 1},
        "Which genes are associated with gastric cancer?",
    )

    print("RETRIEVAL PLAN")
    for key, value in plan.items():
        print(f"{key}: {value}")
