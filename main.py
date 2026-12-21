
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor
from retrieval.agentic_retriever import AgenticRetriever


def parse_args():
    parser = argparse.ArgumentParser(
        description="Adaptive Multi-Hop Agentic GraphRAG for Gastric Cancer"
    )

    parser.add_argument(
        "--question",
        required=True,
        help="Biomedical question",
    )

    parser.add_argument(
        "--config",
        default="config.yaml",
        help="YAML configuration path",
    )

    parser.add_argument(
        "--output",
        help="Optional JSON output path",
    )

    parser.add_argument(
        "--disable-ner",
        action="store_true",
        help="Skip NER for orchestration testing only",
    )

    parser.add_argument(
        "--query-only",
        action="store_true",
        help="Run query processing without retrieval",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    processor = None

    try:
        # --------------------------------------------------
        # STEP 1: Load configuration
        # --------------------------------------------------

        config = load_config(args.config)

        # --------------------------------------------------
        # STEP 2: Initialize query processing
        # --------------------------------------------------

        processor = QueryProcessor(
            config.raw,
            disable_ner=args.disable_ner,
        )

        # --------------------------------------------------
        # STEP 3: Process natural-language question
        # --------------------------------------------------

        query_result = processor.process(args.question)

        print("\nQUERY PROCESSING COMPLETED")

        # --------------------------------------------------
        # STEP 4: Query-only mode (optional)
        # --------------------------------------------------

        if args.query_only:
            final_result = {
                "status": "success",
                "mode": "query_processing_only",
                "question": args.question,
                "query_processing": query_result.to_dict(),
            }

        else:
            # ----------------------------------------------
            # STEP 5: Initialize Agentic Retriever
            # ----------------------------------------------

            agentic_retriever = AgenticRetriever(
                processor.graph_resolver.driver
            )

            # ----------------------------------------------
            # STEP 6: Execute retrieval
            # ----------------------------------------------

            print("\nAGENTIC RETRIEVAL STARTED")

            retrieval_result = agentic_retriever.retrieve(
                query_result
            )

            # ----------------------------------------------
            # STEP 7: Combine both module outputs
            # ----------------------------------------------

            final_result = {
                "status": retrieval_result.get(
                    "status", "unknown"
                ),
                "mode": "query_processing_and_agentic_retrieval",
                "question": args.question,
                "query_processing": query_result.to_dict(),
                "agentic_retrieval": retrieval_result,
            }

        # --------------------------------------------------
        # STEP 8: Convert output to JSON
        # --------------------------------------------------

        rendered = json.dumps(
            final_result,
            indent=2,
            ensure_ascii=False,
        )

        print("\nFINAL SYSTEM OUTPUT")
        print(rendered)

        # --------------------------------------------------
        # STEP 9: Save output if requested
        # --------------------------------------------------

        if args.output:
            output_path = Path(args.output)

            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            output_path.write_text(
                rendered,
                encoding="utf-8",
            )

            print(
                f"\nSaved result to: {output_path.resolve()}"
            )

    except Exception:
        logging.exception("GraphRAG execution failed")
        raise

    finally:
        if processor is not None:
            processor.close()


if __name__ == "__main__":
    main()
