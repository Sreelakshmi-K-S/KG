
from __future__ import annotations

import logging
from typing import Any

from neo4j import Driver

from retrieval.semantic_retriever import SemanticRetriever

logger = logging.getLogger(__name__)


class HybridRetriever:
    """
    Combines semantic entity retrieval with Neo4j graph traversal.

    Semantic retrieval identifies relevant biomedical entities.
    Graph traversal explores their actual connected neighbours.

    Relationship endpoint names and labels are retrieved using
    startNode(r) and endNode(r), preserving Neo4j direction.
    """

    def __init__(
        self,
        driver: Driver,
        semantic_retriever: SemanticRetriever | None = None,
        max_neighbors_per_candidate: int = 20,
    ) -> None:

        if max_neighbors_per_candidate < 1:
            raise ValueError(
                "max_neighbors_per_candidate must be at least 1."
            )

        self.driver = driver

        self.semantic_retriever = (
            semantic_retriever or SemanticRetriever(driver)
        )

        self.max_neighbors_per_candidate = (
            max_neighbors_per_candidate
        )

    def _expand_graph(
        self,
        semantic_candidates: list[dict[str, Any]],
        target_entity_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Expand semantic candidates through actual graph edges."""

        if not semantic_candidates:
            return []

        candidate_names = list({
            item["target_name"]
            for item in semantic_candidates
        })

        query = """
        MATCH (candidate:Entity)-[r:RELATION]-(target:Entity)

        WHERE toLower(trim(candidate.name)) IN $candidate_names
          AND (
              size($target_types) = 0
              OR any(
                  label IN labels(target)
                  WHERE label IN $target_types
              )
          )

        RETURN
            candidate.name AS candidate_name,
            labels(candidate) AS candidate_labels,

            target.name AS target_name,
            elementId(target) AS target_element_id,
            labels(target) AS target_labels,

            r.type AS relationship_type,
            r.evidence_count AS evidence_count,

            startNode(r).name AS relationship_start,
            endNode(r).name AS relationship_end,

            labels(startNode(r)) AS relationship_start_labels,
            labels(endNode(r)) AS relationship_end_labels

        LIMIT $result_limit
        """

        with self.driver.session() as session:

            records = session.run(
                query,
                candidate_names=candidate_names,
                target_types=target_entity_types or [],
                result_limit=(
                    len(candidate_names)
                    * self.max_neighbors_per_candidate
                ),
            )

            graph_results = [
                dict(record)
                for record in records
            ]

        return graph_results

    def retrieve(
        self,
        source_entities: list[str],
        top_k: int = 10,
        min_similarity: float = 0.0,
        target_entity_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Perform semantic retrieval followed by graph expansion.
        """

        semantic_results = self.semantic_retriever.retrieve(
            source_entities=source_entities,
            top_k=top_k,
            min_similarity=min_similarity,
        )

        if not semantic_results:
            return []

        graph_results = self._expand_graph(
            semantic_results,
            target_entity_types,
        )

        semantic_index = {
            item["target_name"].casefold().strip(): item
            for item in semantic_results
        }

        hybrid_results = []

        for graph_item in graph_results:

            key = (
                graph_item["candidate_name"]
                .casefold()
                .strip()
            )

            semantic_item = semantic_index.get(key)

            if semantic_item is None:
                continue

            result = {
                "source_name": semantic_item["source_name"],

                "semantic_entity": graph_item["candidate_name"],

                "semantic_similarity": semantic_item[
                    "semantic_similarity"
                ],

                "candidate_labels": graph_item[
                    "candidate_labels"
                ],

                "target_name": graph_item["target_name"],

                "target_element_id": graph_item[
                    "target_element_id"
                ],

                "target_labels": graph_item["target_labels"],

                "relationship_type": graph_item[
                    "relationship_type"
                ],

                "evidence_count": graph_item[
                    "evidence_count"
                ],

                # Actual Neo4j relationship endpoints.
                "relationship_start": graph_item[
                    "relationship_start"
                ],

                "relationship_end": graph_item[
                    "relationship_end"
                ],

                # Labels belonging to the actual relationship endpoints.
                "relationship_start_labels": graph_item[
                    "relationship_start_labels"
                ],

                "relationship_end_labels": graph_item[
                    "relationship_end_labels"
                ],

                "retrieval_method": "hybrid",

                "graph_verified": True,
            }

            hybrid_results.append(result)

        # Remove duplicate source-candidate-target-relationship results.
        unique_results = {}

        for item in hybrid_results:

            key = (
                item["source_name"],
                item["semantic_entity"],
                item["target_name"],
                item["relationship_type"],
                item["relationship_start"],
                item["relationship_end"],
            )

            existing = unique_results.get(key)

            if (
                existing is None
                or item["semantic_similarity"]
                > existing["semantic_similarity"]
            ):
                unique_results[key] = item

        results = list(unique_results.values())

        results.sort(
            key=lambda item: (
                item["semantic_similarity"],
                item["evidence_count"] or 0,
            ),
            reverse=True,
        )

        return results
