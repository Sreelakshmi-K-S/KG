
from __future__ import annotations

import json
import logging

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor
from retrieval.multi_hop import MultiHopRetriever
from retrieval.adaptive_controller import AdaptiveRetrievalController


def main():
    logging.basicConfig(level=logging.INFO)

    config = load_config("config.yaml")
    processor = QueryProcessor(config.raw)

    try:
        question = "Which genes are associated with gastric cancer?"

        processed_query = processor.process(question)
        requirements = processed_query.retrieval_requirements

        print("\nQUERY PROCESSING COMPLETED")
        print("Source entities:", requirements["source_entities"])
        print("Target types:", requirements["target_entity_types"])
        print(
            "Suggested hops:",
            requirements["suggested_max_hops"],
        )

        graph_config = config.raw.get("graph", {})
        complexity_config = config.raw.get("complexity", {})

        max_hops = complexity_config.get(
            "max_hops_cap", 5
        )

        retriever = MultiHopRetriever(
            driver=processor.graph_resolver.driver,
            database=graph_config.get("database", "neo4j"),
            max_hops_cap=max_hops,
            result_limit=100,
        )

        controller = AdaptiveRetrievalController(
            retriever=retriever,
            max_hops=max_hops,
            min_unique_targets=5,
            min_evidence_count=1,
        )

        result = controller.retrieve(requirements)

        print("\nADAPTIVE RETRIEVAL SUMMARY")
        print("Status:", result["status"])
        print("Initial hops:", result.get("initial_hop_count"))
        print("Final hops:", result.get("final_hop_count"))
        print("Stopping reason:", result.get("stopping_reason"))
        print("Unique targets:", result.get("unique_target_count"))
        print("Total selected results:", result["total_results"])

        print("\nHOP-BY-HOP EXECUTION HISTORY")
        print(
            json.dumps(
                result["execution_history"],
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nRETRIEVED PATHS")
        print(
            json.dumps(
                result["results"][:10],
                indent=2,
                ensure_ascii=False,
            )
        )

    finally:
        processor.close()


if __name__ == "__main__":
    main()
