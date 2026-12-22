
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor

from retrieval.agentic_retriever import AgenticRetriever

from evidence_integration.evidence_merger import EvidenceMerger
from evidence_integration.evidence_deduplicator import EvidenceDeduplicator
from evidence_integration.context_builder import ContextBuilder

from answer_generation import BiomedicalAnswerGenerator
from answer_verification import AnswerValidator


logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Adaptive Multi-Hop Agentic GraphRAG "
            "for Gastric Cancer"
        )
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
        default="graphrag_output.json",
        help="JSON output path",
    )

    parser.add_argument(
        "--disable-ner",
        action="store_true",
        help="Disable NER for testing",
    )

    parser.add_argument(
        "--query-only",
        action="store_true",
        help="Run query processing only",
    )

    parser.add_argument(
        "--max-evidence-items",
        type=int,
        default=100,
        help="Maximum evidence records included in context",
    )

    parser.add_argument(
        "--model",
        default="llama3.2:3b",
        help="Local Ollama model",
    )

    return parser.parse_args()


def save_output(
    result: dict[str, Any],
    output_path: str,
) -> None:

    path = Path(output_path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    rendered = json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
        default=str,
    )

    path.write_text(
        rendered,
        encoding="utf-8",
    )

    print(f"\nOutput saved to: {path.resolve()}")


def main():

    args = parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
    )

    if args.max_evidence_items <= 0:
        raise ValueError(
            "--max-evidence-items must be greater than zero."
        )

    processor = None

    try:

        # ==================================================
        # STEP 1: LOAD CONFIGURATION
        # ==================================================

        print("\n[1/7] Loading configuration...")

        config = load_config(args.config)

        # ==================================================
        # STEP 2: QUERY PROCESSING
        # ==================================================

        print("\n[2/7] Initializing query processing...")

        processor = QueryProcessor(
            config.raw,
            disable_ner=args.disable_ner,
        )

        print("\nProcessing biomedical question...")

        query_result = processor.process(
            args.question
        )

        query_data = query_result.to_dict()

        print("QUERY PROCESSING COMPLETED")

        # ==================================================
        # OPTIONAL QUERY-ONLY MODE
        # ==================================================

        if args.query_only:

            final_result = {
                "status": "success",
                "mode": "query_processing_only",
                "question": args.question,
                "query_processing": query_data,
            }

        else:

            # ==================================================
            # STEP 3: ADAPTIVE AGENTIC RETRIEVAL
            # ==================================================

            print(
                "\n[3/7] Initializing adaptive agentic retrieval..."
            )

            if processor.graph_resolver is None:
                raise RuntimeError(
                    "Neo4j graph resolver is not initialized. "
                    "Check graph.enabled in config.yaml."
                )

            agentic_retriever = AgenticRetriever(
                driver=processor.graph_resolver.driver
            )

            print("\nExecuting graph retrieval...")

            retrieval_result = agentic_retriever.retrieve(
                query_result
            )

            retrieval_status = retrieval_result.get(
                "status",
                "unknown",
            )

            print(
                "AGENTIC RETRIEVAL COMPLETED"
            )

            print(
                "Retrieval status:",
                retrieval_status,
            )

            print(
                "Retrieved records:",
                retrieval_result.get(
                    "total_results",
                    len(retrieval_result.get("results", [])),
                ),
            )

            # ==================================================
            # STEP 4: EVIDENCE INTEGRATION
            # ==================================================

            print(
                "\n[4/7] Integrating retrieved evidence..."
            )

            # 4A: Merge retrieval results.
            evidence_merger = EvidenceMerger()

            merged_evidence = evidence_merger.merge_single(
                retrieval_result
            )

            print(
                "Merged evidence:",
                len(merged_evidence),
            )

            # 4B: Remove duplicate evidence.
            evidence_deduplicator = EvidenceDeduplicator()

            unique_evidence = (
                evidence_deduplicator.deduplicate(
                    merged_evidence
                )
            )

            print(
                "Unique evidence:",
                len(unique_evidence),
            )

            # 4C: Build structured evidence context.
            # ContextBuilder internally uses EvidenceOrganizer.

            context_builder = ContextBuilder(
                max_evidence_items=args.max_evidence_items
            )

            evidence_context = context_builder.build(
                question=args.question,
                evidence_items=unique_evidence,
                retrieval_metadata={
                    "retrieval_status": retrieval_status,
                    "retrieval_method": retrieval_result.get(
                        "retrieval_method",
                        "unknown",
                    ),
                    "total_retrieved": retrieval_result.get(
                        "total_results",
                        len(merged_evidence),
                    ),
                    "merged_evidence_count": len(
                        merged_evidence
                    ),
                    "unique_evidence_count": len(
                        unique_evidence
                    ),
                    "retrieval_plan": retrieval_result.get(
                        "retrieval_plan",
                        {},
                    ),
                    "gap_analysis": retrieval_result.get(
                        "gap_analysis",
                        {},
                    ),
                    "execution_history": retrieval_result.get(
                        "execution_history",
                        [],
                    ),
                },
            )

            print(
                "Evidence context constructed."
            )

            print(
                "Evidence included:",
                evidence_context[
                    "included_evidence_count"
                ],
            )

            # ==================================================
            # STEP 5: ANSWER GENERATION
            # ==================================================

            print(
                "\n[5/7] Generating biomedical answer..."
            )

            answer_generator = BiomedicalAnswerGenerator(
                model=args.model
            )

            generated_answer = answer_generator.generate(
                evidence_context
            )

            print(
                "ANSWER GENERATION COMPLETED"
            )

            print(
                "Answer status:",
                generated_answer.get(
                    "status",
                    "unknown",
                ),
            )

            # ==================================================
            # STEP 6: ANSWER VERIFICATION
            # ==================================================

            print(
                "\n[6/7] Verifying generated answer..."
            )

            answer_validator = AnswerValidator()

            verification_result = answer_validator.validate(
                generated_answer,
                evidence_context,
            )

            print(
                "ANSWER VERIFICATION COMPLETED"
            )

            print(
                "Verification status:",
                verification_result.get(
                    "status",
                    "unknown",
                ),
            )

            # ==================================================
            # STEP 7: COMBINE ALL MODULE OUTPUTS
            # ==================================================

            print(
                "\n[7/7] Combining final system output..."
            )

            final_result = {
                "status": "success",
                "mode": "complete_graphrag_pipeline",

                "question": args.question,

                "query_processing": query_data,

                "agentic_retrieval": retrieval_result,

                "evidence_integration": {
                    "merged_evidence_count": len(
                        merged_evidence
                    ),
                    "unique_evidence_count": len(
                        unique_evidence
                    ),
                    "evidence_context": evidence_context,
                },

                "answer_generation": generated_answer,

                "answer_verification": verification_result,
            }

        # ==================================================
        # DISPLAY AND SAVE FINAL OUTPUT
        # ==================================================

        rendered = json.dumps(
            final_result,
            indent=2,
            ensure_ascii=False,
            default=str,
        )

        print(
            "\n=========================================="
        )

        print("FINAL GRAPHRAG SYSTEM OUTPUT")

        print(
            "=========================================="
        )

        print(rendered)

        save_output(
            final_result,
            args.output,
        )

    except Exception:

        logger.exception(
            "GraphRAG execution failed."
        )

        raise

    finally:

        if processor is not None:
            processor.close()

        print(
            "\nGraphRAG execution finished."
        )


if __name__ == "__main__":
    main()
