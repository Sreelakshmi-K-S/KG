
from __future__ import annotations

import json
import logging

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor
from retrieval.single_hop import SingleHopRetriever


def main():
    logging.basicConfig(level=logging.INFO)

    config = load_config("config.yaml")
    processor = QueryProcessor(config.raw)

    try:
        question = "Which genes are associated with gastric cancer?"

        # Stage 1: Process the biomedical question.
        processed_query = processor.process(question)

        print("\nQUERY PROCESSING COMPLETED")

        requirements = processed_query.retrieval_requirements

        print("\nResolved source entities:")
        print(requirements["source_entities"])

        print("\nResolved source IDs:")
        print(requirements["source_entity_ids"])

        # Stage 2: Retrieve directly connected graph entities.
        graph_config = config.raw.get("graph", {})

        retriever = SingleHopRetriever(
            driver=processor.graph_resolver.driver,
            database=graph_config.get("database", "neo4j"),
        )

        retrieval_result = retriever.retrieve(requirements)

        print("\nSINGLE-HOP RETRIEVAL RESULTS")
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
