
from __future__ import annotations

import json
import logging

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor
from retrieval.multi_hop import MultiHopRetriever


def main():
    logging.basicConfig(level=logging.INFO)

    config = load_config("config.yaml")
    processor = QueryProcessor(config.raw)

    try:
        question = "Which genes are associated with gastric cancer?"

        # Stage 1: Process the question.
        processed_query = processor.process(question)

        requirements = processed_query.retrieval_requirements

        print("\nQUERY PROCESSING COMPLETED")
        print("Source entities:", requirements["source_entities"])
        print("Target types:", requirements["target_entity_types"])

        # Stage 2: Initialize multi-hop retrieval.
        graph_config = config.raw.get("graph", {})
        complexity_config = config.raw.get("complexity", {})

        retriever = MultiHopRetriever(
            driver=processor.graph_resolver.driver,
            database=graph_config.get("database", "neo4j"),
            max_hops_cap=complexity_config.get(
                "max_hops_cap", 5
            ),
            result_limit=100,
        )

        # Stage 3: Explicitly test two-hop retrieval.
        retrieval_result = retriever.retrieve(
            requirements,
            max_hops=2,
        )

        print("\nMULTI-HOP RETRIEVAL RESULTS")
        print(
            json.dumps(
                retrieval_result,
                indent=2,
                ensure_ascii=False,
            )
        )

    finally:
        processor.close()


if __name__ == "__main__":
    main()
