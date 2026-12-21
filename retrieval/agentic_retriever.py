
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from neo4j import Driver

from retrieval.single_hop import SingleHopRetriever
from retrieval.multi_hop import MultiHopRetriever
from retrieval.adaptive_controller import AdaptiveRetrievalController
from retrieval.semantic_retriever import SemanticRetriever
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.retrieval_planner import RetrievalPlanner
from retrieval.evidence_ranker import EvidenceRanker
from retrieval.gap_detector import RetrievalGapDetector
from retrieval.relationship_validator import RelationshipValidator

logger = logging.getLogger(__name__)


class AgenticRetriever:
    """
    Coordinates adaptive biomedical knowledge graph retrieval.

    Supported strategies:
        1. Single-hop
        2. Multi-hop
        3. Semantic
        4. Hybrid

    The orchestrator plans, executes, ranks, evaluates and
    records retrieval decisions.

    It does not modify the Neo4j knowledge graph.
    """

    VALID_STRATEGIES = {
        "single_hop",
        "multi_hop",
        "semantic",
        "hybrid",
    }

    def __init__(
        self,
        driver: Driver,
        database: str = "neo4j",
        embedding_file: str | Path = (
            "data/mkg_gc_original/embedding_vectors.npz"
        ),
        max_hops: int = 5,
        min_unique_targets: int = 5,
        min_evidence_count: int = 1,
        semantic_top_k: int = 10,
        strategy_override: str | None = None,
    ) -> None:

        if (
            strategy_override is not None
            and strategy_override not in self.VALID_STRATEGIES
        ):
            raise ValueError(
                f"Invalid strategy_override: {strategy_override}. "
                f"Choose from {sorted(self.VALID_STRATEGIES)}."
            )

        self.driver = driver
        self.database = database

        self.max_hops = max_hops
        self.min_unique_targets = min_unique_targets
        self.min_evidence_count = min_evidence_count
        self.semantic_top_k = semantic_top_k
        self.strategy_override = strategy_override

        # Retrieval components.
        self.single_hop_retriever = SingleHopRetriever(
            driver=driver,
            database=database,
        )

        self.multi_hop_retriever = MultiHopRetriever(
            driver=driver,
            database=database,
            max_hops_cap=max_hops,
        )

        self.evidence_ranker = EvidenceRanker()

        self.adaptive_controller = AdaptiveRetrievalController(
            retriever=self.multi_hop_retriever,
            max_hops=max_hops,
            min_unique_targets=min_unique_targets,
            min_evidence_count=min_evidence_count,
            evidence_ranker=self.evidence_ranker,
        )

        self.semantic_retriever = SemanticRetriever(
            driver=driver,
            embedding_file=embedding_file,
        )

        self.hybrid_retriever = HybridRetriever(
            driver=driver,
            semantic_retriever=self.semantic_retriever,
        )

        self.relationship_validator = RelationshipValidator()

        self.gap_detector = RetrievalGapDetector(
            min_unique_targets=min_unique_targets,
            min_evidence_count=min_evidence_count,
        )

        self.planner = RetrievalPlanner(
            max_hops=max_hops,
            semantic_available=True,
            graph_available=True,
        )

    @staticmethod
    def _get_value(
        obj: Any,
        key: str,
        default: Any = None,
    ) -> Any:

        if isinstance(obj, dict):
            return obj.get(key, default)

        return getattr(obj, key, default)

    @staticmethod
    def _normalize_requirements(
        requirements: dict[str, Any],
    ) -> dict[str, Any]:

        normalized = dict(requirements)

        normalized["source_entities"] = [
            str(name).casefold().strip()
            for name in normalized.get("source_entities", [])
        ]

        normalized["target_entity_types"] = (
            normalized.get("target_entity_types", [])
        )

        return normalized

    def _validate_relationship(
        self,
        relationship: dict[str, Any],
        source_labels: list[str],
        target_labels: list[str],
    ) -> dict[str, Any]:

        return self.relationship_validator.validate_relationship(
            relationship,
            source_labels,
            target_labels,
        )

    def _normalize_single_hop(
        self,
        result: dict[str, Any],
    ) -> list[dict[str, Any]]:

        normalized_results = []

        for item in result.get("results", []):

            relationship = {
                "source": item["source_name"],
                "target": item["target_name"],
                "relationship_type": item["relationship_type"],
                "evidence_count": item.get("evidence_count"),
                "direction": item.get("direction"),
            }

            # Retrieve source labels for validation.
            source_query = """
            MATCH (n:Entity)
            WHERE toLower(trim(n.name)) = $name
            RETURN labels(n) AS labels
            LIMIT 1
            """

            with self.driver.session(
                database=self.database
            ) as session:
                source_record = session.run(
                    source_query,
                    name=item["source_name"].casefold().strip(),
                ).single()

            source_labels = (
                source_record["labels"]
                if source_record else ["Entity"]
            )

            relationship["validation"] = (
                self._validate_relationship(
                    relationship,
                    source_labels,
                    item["target_labels"],
                )
            )

            normalized_results.append({
                "source_id": item["source_id"],
                "source_name": item["source_name"],
                "source_labels": source_labels,
                "target_id": item["target_id"],
                "target_name": item["target_name"],
                "target_labels": item["target_labels"],
                "hop_count": 1,
                "path_nodes": [
                    item["source_name"],
                    item["target_name"],
                ],
                "path_relationships": [relationship],
                "retrieval_method": "single_hop",
            })

        return normalized_results

    def _normalize_hybrid(
        self,
        results: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        normalized_results = []

        for item in results:

            relationship = {
                "source": item["relationship_start"],
                "target": item["relationship_end"],
                "relationship_type": item["relationship_type"],
                "evidence_count": item.get("evidence_count"),
            }

            relationship["validation"] = (
                self._validate_relationship(
                    relationship,
                    item["candidate_labels"],
                    item["target_labels"],
                )
            )

            normalized_results.append({
                "source_id": None,
                "source_name": item["source_name"],
                "source_labels": [],
                "semantic_entity": item["semantic_entity"],
                "target_id": item["target_element_id"],
                "target_name": item["target_name"],
                "target_labels": item["target_labels"],
                "hop_count": 1,
                "path_nodes": [
                    item["semantic_entity"],
                    item["target_name"],
                ],
                "path_relationships": [relationship],
                "semantic_similarity": item[
                    "semantic_similarity"
                ],
                "retrieval_method": "hybrid",
            })

        return normalized_results

    def _execute(
        self,
        plan: dict[str, Any],
        requirements: dict[str, Any],
    ) -> dict[str, Any]:

        strategy = plan["strategy"]

        if strategy == "single_hop":

            raw = self.single_hop_retriever.retrieve(
                requirements
            )

            results = self._normalize_single_hop(raw)

            ranked = self.evidence_ranker.rank_results(
                results,
                requirements["target_entity_types"],
            )

            return {
                "status": raw["status"],
                "retrieval_method": "single_hop",
                "results": ranked,
                "total_results": len(ranked),
                "execution_history": [{
                    "strategy": "single_hop",
                    "result_count": len(ranked),
                }],
            }

        if strategy == "multi_hop":

            adaptive_requirements = dict(requirements)

            adaptive_requirements["suggested_max_hops"] = (
                plan["initial_hops"]
            )

            raw = self.adaptive_controller.retrieve(
                adaptive_requirements
            )

            return raw

        if strategy == "semantic":

            results = self.semantic_retriever.retrieve(
                source_entities=requirements["source_entities"],
                top_k=self.semantic_top_k,
                target_entity_types=(
                    requirements["target_entity_types"]
                ),
            )

            ranked = self.evidence_ranker.rank_results(
                results,
                requirements["target_entity_types"],
            )

            return {
                "status": "success" if ranked else "no_results",
                "retrieval_method": "semantic",
                "results": ranked,
                "total_results": len(ranked),
                "execution_history": [{
                    "strategy": "semantic",
                    "semantic_candidate_count": len(ranked),
                }],
            }

        if strategy == "hybrid":

            results = self.hybrid_retriever.retrieve(
                source_entities=requirements["source_entities"],
                top_k=self.semantic_top_k,
                target_entity_types=(
                    requirements["target_entity_types"]
                ),
            )

            normalized = self._normalize_hybrid(results)

            ranked = self.evidence_ranker.rank_results(
                normalized,
                requirements["target_entity_types"],
            )

            return {
                "status": "success" if ranked else "no_results",
                "retrieval_method": "hybrid",
                "results": ranked,
                "total_results": len(ranked),
                "execution_history": [{
                    "strategy": "hybrid",
                    "semantic_graph_path_count": len(ranked),
                }],
            }

        raise ValueError(
            f"Unsupported retrieval strategy: {strategy}"
        )

    def retrieve(
        self,
        query: Any,
    ) -> dict[str, Any]:
        """
        Execute the complete agentic retrieval workflow.

        Accepts a BiomedicalQuery object or a dictionary
        containing query-processing information.
        """

        requirements = self._get_value(
            query,
            "retrieval_requirements",
            {},
        )

        if not isinstance(requirements, dict):
            return {
                "status": "invalid_query",
                "reason": "Retrieval requirements are invalid.",
                "results": [],
            }

        requirements = self._normalize_requirements(
            requirements
        )

        question = self._get_value(
            query,
            "original_question",
            "",
        )

        intent = self._get_value(
            query,
            "intent",
            None,
        )

        complexity = self._get_value(
            query,
            "complexity",
            None,
        )

        # STEP 1: Plan retrieval.
        plan = self.planner.create_plan(
            retrieval_requirements=requirements,
            intent=intent,
            complexity=complexity,
            question=question,
        )

        if plan.get("status") != "success":
            return {
                "status": "planning_failed",
                "plan": plan,
                "results": [],
            }

        # STEP 1A: Apply optional strategy override.
        # Automatic planning remains unchanged when override is None.
        if self.strategy_override is not None:

            selected_strategy = self.strategy_override

            plan["strategy"] = selected_strategy

            plan["semantic_retrieval_required"] = (
                selected_strategy in {"semantic", "hybrid"}
            )

            plan["graph_retrieval_required"] = (
                selected_strategy in {
                    "single_hop",
                    "multi_hop",
                    "hybrid",
                }
            )

            # Only multi-hop currently uses adaptive expansion.
            plan["allow_adaptive_expansion"] = (
                selected_strategy == "multi_hop"
            )

            if selected_strategy in {"multi_hop", "hybrid"}:
                plan["initial_hops"] = min(
                    self.max_hops,
                    max(2, plan.get("initial_hops", 2)),
                )
            else:
                plan["initial_hops"] = 1

            plan["planning_reason"] = (
                "Strategy explicitly selected using "
                f"strategy_override='{selected_strategy}'."
            )

            logger.info(
                "Retrieval strategy overridden: %s",
                selected_strategy,
            )

        if not plan.get("executable"):
            return {
                "status": "strategy_unavailable",
                "plan": plan,
                "missing_components": plan.get(
                    "missing_components", []
                ),
                "results": [],
            }

        # STEP 2: Execute selected strategy.
        execution = self._execute(
            plan,
            requirements,
        )

        results = execution.get("results", [])

        # STEP 3: Detect retrieval gaps.
        # Semantic-only results do not contain graph relationships,
        # so their coverage is assessed separately.
        if plan["strategy"] == "semantic":

            unique_targets = {
                item.get("target_name")
                for item in results
                if item.get("target_name")
            }

            gaps = {
                "status": (
                    "sufficient"
                    if len(unique_targets) >= self.min_unique_targets
                    else "gaps_detected"
                ),
                "retrieval_type": "semantic",
                "unique_target_count": len(unique_targets),
                "minimum_required_targets": (
                    self.min_unique_targets
                ),
                "requires_further_retrieval": (
                    len(unique_targets) < self.min_unique_targets
                ),
                "gaps": (
                    [{
                        "gap_type": "insufficient_semantic_candidates",
                        "recommended_action": "increase_semantic_top_k",
                    }]
                    if len(unique_targets) < self.min_unique_targets
                    else []
                ),
            }

        else:

            gaps = self.gap_detector.detect_gaps(
                results,
                requirements["target_entity_types"],
            )

        # STEP 4: Summarize decisions.
        execution_history = execution.get(
            "execution_history", []
        )

        return {
            "status": execution.get(
                "status", "unknown"
            ),

            "original_question": question,

            "retrieval_plan": plan,

            "retrieval_method": plan["strategy"],

            "total_results": len(results),

            "unique_target_count": gaps.get(
                "unique_target_count", 0
            ),

            "results": results,

            "gap_analysis": gaps,

            "execution_history": execution_history,

            "agent_decisions": {
                "selected_strategy": plan["strategy"],
                "planning_reason": plan["planning_reason"],
                "adaptive_expansion_allowed": plan[
                    "allow_adaptive_expansion"
                ],
                "further_retrieval_required": gaps[
                    "requires_further_retrieval"
                ],
            },
        }
