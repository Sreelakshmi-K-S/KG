
from __future__ import annotations

from typing import Any

from neo4j import Driver

from retrieval.relationship_validator import RelationshipValidator


class MultiHopRetriever:
    """
    Retrieves biomedical entities through multiple
    relationship levels in the Neo4j knowledge graph.

    Also validates relationship categories against
    the labels of their endpoint entities.
    """

    def __init__(
        self,
        driver: Driver,
        database: str = "neo4j",
        max_hops_cap: int = 5,
        result_limit: int = 100,
    ) -> None:

        if not 1 <= max_hops_cap <= 5:
            raise ValueError("max_hops_cap must be between 1 and 5")

        if result_limit < 1:
            raise ValueError("result_limit must be at least 1")

        self.driver = driver
        self.database = database
        self.max_hops_cap = max_hops_cap
        self.result_limit = result_limit

        self.relationship_validator = RelationshipValidator()

    def retrieve(
        self,
        retrieval_requirements: dict[str, Any],
        max_hops: int | None = None,
    ) -> dict[str, Any]:

        source_names = retrieval_requirements.get(
            "source_entities", []
        )

        target_types = retrieval_requirements.get(
            "target_entity_types", []
        )

        if not source_names:
            return {
                "status": "no_source_entities",
                "retrieval_method": "multi_hop",
                "total_results": 0,
                "results": [],
            }

        if max_hops is None:
            max_hops = retrieval_requirements.get(
                "suggested_max_hops", 1
            )

        if not isinstance(max_hops, int) or isinstance(max_hops, bool):
            raise ValueError("max_hops must be an integer")

        if not 1 <= max_hops <= self.max_hops_cap:
            raise ValueError(
                f"max_hops must be between 1 and "
                f"{self.max_hops_cap}"
            )

        normalized_names = [
            name.casefold().strip()
            for name in source_names
        ]

        query = f"""
        MATCH p =
            (source:Entity)-[:RELATION*1..{max_hops}]-(target:Entity)

        WHERE toLower(source.name) IN $source_names

          AND source <> target

          AND all(
              node IN nodes(p)
              WHERE single(other IN nodes(p) WHERE other = node)
          )

          AND (
              size($target_types) = 0
              OR any(
                  label IN labels(target)
                  WHERE label IN $target_types
              )
          )

        RETURN
            elementId(source) AS source_id,
            source.name AS source_name,
            labels(source) AS source_labels,

            elementId(target) AS target_id,
            target.name AS target_name,
            labels(target) AS target_labels,

            length(p) AS hop_count,

            [node IN nodes(p) | node.name] AS path_nodes,

            [rel IN relationships(p) | {{
                source: startNode(rel).name,
                source_labels: labels(startNode(rel)),
                target: endNode(rel).name,
                target_labels: labels(endNode(rel)),
                relationship_type: rel.type,
                evidence_count: rel.evidence_count
            }}] AS path_relationships

        LIMIT $result_limit
        """

        with self.driver.session(
            database=self.database
        ) as session:

            records = session.run(
                query,
                source_names=normalized_names,
                target_types=target_types,
                result_limit=self.result_limit,
            )

            results = [
                record.data()
                for record in records
            ]

        # Validate every relationship in every retrieved path.
        for result in results:

            for relationship in result.get(
                "path_relationships", []
            ):

                validation = (
                    self.relationship_validator.validate_relationship(
                        relationship=relationship,
                        source_labels=relationship.get(
                            "source_labels", []
                        ),
                        target_labels=relationship.get(
                            "target_labels", []
                        ),
                    )
                )

                relationship["validation"] = validation

        return {
            "status": (
                "success" if results else "no_results"
            ),
            "retrieval_method": "multi_hop",
            "max_hops": max_hops,
            "total_results": len(results),
            "results": results,
        }
