
from __future__ import annotations

from typing import Any

from neo4j import Driver


class SingleHopRetriever:
    """
    Retrieves biomedical entities directly connected
    to resolved source entities in Neo4j.
    """

    def __init__(
        self,
        driver: Driver,
        database: str = "neo4j",
    ) -> None:
        self.driver = driver
        self.database = database

    def retrieve(
        self,
        retrieval_requirements: dict[str, Any],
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
                "retrieval_method": "single_hop",
                "total_results": 0,
                "results": [],
            }

        query = """
        MATCH (source:Entity)-[r:RELATION]-(target:Entity)

        WHERE toLower(source.name) IN $source_names

          AND (
              size($target_types) = 0
              OR any(
                  label IN labels(target)
                  WHERE label IN $target_types
              )
          )

        RETURN DISTINCT
            elementId(source) AS source_id,
            source.name AS source_name,
            elementId(target) AS target_id,
            target.name AS target_name,
            labels(target) AS target_labels,
            r.type AS relationship_type,
            r.evidence_count AS evidence_count,
            CASE
                WHEN startNode(r) = source THEN "OUTGOING"
                ELSE "INCOMING"
            END AS direction

        ORDER BY target_name
        """

        normalized_names = [
            name.casefold().strip()
            for name in source_names
        ]

        with self.driver.session(
            database=self.database
        ) as session:

            records = session.run(
                query,
                source_names=normalized_names,
                target_types=target_types,
            )

            results = [
                record.data()
                for record in records
            ]

        return {
            "status": (
                "success" if results else "no_results"
            ),
            "retrieval_method": "single_hop",
            "total_results": len(results),
            "results": results,
        }
