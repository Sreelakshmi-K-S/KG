
from __future__ import annotations

import logging
from typing import Any

from .llm_client import OllamaClient
from .prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)


class BiomedicalAnswerGenerator:
    """
    Generates evidence-grounded biomedical answers.

    Python handles structured evidence extraction and exact counts.
    The local LLM provides a concise natural-language interpretation.

    Structural consistency and traceability do not establish
    biological correctness.
    """

    def __init__(
        self,
        model: str = "llama3.2:3b",
        timeout: int = 600,
    ) -> None:

        self.llm_client = OllamaClient(
            model=model,
            timeout=timeout,
        )

        self.prompt_builder = PromptBuilder()

    def generate(
        self,
        context: dict[str, Any],
    ) -> dict[str, Any]:

        evidence = context.get("evidence", [])

        question = context.get(
            "question",
            context.get("original_question", ""),
        )

        evidence_truncated = context.get(
            "truncated",
            context.get("evidence_truncated", False),
        )

        if not isinstance(evidence, list) or not evidence:

            return {
                "status": "insufficient_evidence",
                "question": question,
                "answer": (
                    "The knowledge graph did not provide "
                    "sufficient evidence to answer this question."
                ),
                "model": self.llm_client.model,
                "llm_status": "not_generated",
                "llm_error": None,
                "evidence_count": 0,
                "consistent_gene_count": 0,
                "other_gene_count": 0,
                "other_recorded_relationship_count": 0,
                "context_type": context.get(
                    "context_type",
                    "unknown",
                ),
                "evidence_truncated": evidence_truncated,
            }

        # --------------------------------------------------
        # STEP 1: Extract structured graph evidence.
        # --------------------------------------------------

        extracted = self.prompt_builder._extract_gene_evidence(
            evidence
        )

        consistent_genes = extracted[
            "consistent_gene_associations"
        ]

        other_genes = extracted[
            "other_gene_associations"
        ]

        other_relationships = extracted[
            "other_recorded_relationships"
        ]

        consistent_count = len(consistent_genes)
        unverified_count = len(other_genes)
        other_relationship_count = len(other_relationships)

        # --------------------------------------------------
        # STEP 2: Generate a concise LLM interpretation.
        # --------------------------------------------------

        explanation = ""
        llm_status = "not_generated"
        llm_error = None

        try:

            prompt = self.prompt_builder.build(context)

            explanation = self.llm_client.generate(
                prompt=prompt,
                temperature=0.1,
            )

            if explanation.strip():

                llm_status = "success"

            else:

                llm_status = "empty_response"
                llm_error = (
                    "The language model returned an empty explanation."
                )

        except (RuntimeError, TimeoutError, OSError) as exc:

            llm_status = "unavailable"
            llm_error = str(exc)

            logger.warning(
                "LLM generation unavailable: %s",
                exc,
            )

        # --------------------------------------------------
        # STEP 3: Build deterministic answer.
        # Python controls all numerical counts and lists.
        # --------------------------------------------------

        lines = [

            "QUESTION",

            question or "Question not supplied.",

            "",

            "1. DIRECT ANSWER",

            (
                "The following answer is based on relationships "
                "retrieved from the biomedical knowledge graph."
            ),

            "",

            "2. GENE-DISEASE ASSOCIATIONS",

            (
                f"Total unique gene-disease association records "
                f"marked structurally consistent: {consistent_count}"
            ),

            "",

        ]

        if consistent_genes:

            for index, item in enumerate(
                consistent_genes,
                start=1,
            ):

                lines.append(
                    f"{index}. "
                    f"Gene: {item['gene']} | "
                    f"Disease: {item['associated_disease']} | "
                    f"Relationship: {item['relationship_type']} | "
                    f"Validation: {item['validation_status']} | "
                    f"Evidence count: {item['evidence_count']}"
                )

        else:

            lines.append(
                "No structurally consistent gene-disease "
                "association records were extracted."
            )

        # --------------------------------------------------
        # STEP 4: Other gene-disease associations.
        # --------------------------------------------------

        lines.extend([

            "",

            "3. OTHER GENE-DISEASE ASSOCIATIONS",

            (
                f"Total records requiring caution: "
                f"{unverified_count}"
            ),

            "",

        ])

        if other_genes:

            for index, item in enumerate(
                other_genes,
                start=1,
            ):

                lines.append(
                    f"{index}. "
                    f"Gene: {item['gene']} | "
                    f"Disease: {item['associated_disease']} | "
                    f"Relationship: {item['relationship_type']} | "
                    f"Validation: {item['validation_status']}"
                )

        else:

            lines.append(
                "No additional unverified gene-disease "
                "association records were extracted."
            )

        # --------------------------------------------------
        # STEP 5: Other recorded relationships.
        # --------------------------------------------------

        lines.extend([

            "",

            "4. OTHER RECORDED RELATIONSHIPS",

            (
                f"Total unique other relationship records: "
                f"{other_relationship_count}"
            ),

            "",

        ])

        if other_relationships:

            for index, item in enumerate(
                other_relationships,
                start=1,
            ):

                lines.append(
                    f"{index}. "
                    f"Source: {item['source']} | "
                    f"Target: {item['target']} | "
                    f"Relationship: {item['relationship_type']} | "
                    f"Validation: {item['validation_status']} | "
                    f"Evidence count: {item['evidence_count']}"
                )

        else:

            lines.append(
                "No additional relationship types were extracted."
            )

        # --------------------------------------------------
        # STEP 6: LLM biological interpretation.
        # --------------------------------------------------

        lines.extend([

            "",

            "5. BIOLOGICAL INTERPRETATION",

        ])

        if explanation:

            lines.append(explanation.strip())

        else:

            lines.append(
                "A natural-language interpretation could not "
                "be generated by the local language model. "
                "The structured graph evidence is retained above."
            )

        # --------------------------------------------------
        # STEP 7: Evidence limitations.
        # --------------------------------------------------

        lines.extend([

            "",

            "6. EVIDENCE LIMITATIONS",

            (
                "Structural consistency and graph traceability "
                "do not establish biological correctness."
            ),

            (
                "The extracted counts represent unique relationship "
                "records in the supplied evidence context, not "
                "necessarily unique biological genes or independent "
                "scientific studies."
            ),

            (
                "Gene-gene relationship labels do not guarantee "
                "that both endpoints are biological genes. "
                "Experimental materials and other entity types "
                "may also occur in the graph."
            ),

        ])

        if evidence_truncated:

            lines.append(
                "The evidence context was truncated. Therefore, "
                "the extracted records may not represent all "
                "relationships available in the knowledge graph."
            )

        # Explicitly avoid inventing pathway evidence.
        pathway_evidence = [
            item
            for item in other_relationships
            if "PATHWAY" in item["relationship_type"].upper()
        ]

        if not pathway_evidence:

            lines.append(
                "No explicitly labelled pathway relationship "
                "was identified in the extracted relationship records. "
                "A specific biological pathway cannot therefore "
                "be established from these records alone."
            )

        if llm_error:

            lines.append(
                f"LLM generation status: {llm_status}. "
                f"Details: {llm_error}"
            )

        # --------------------------------------------------
        # STEP 8: Return structured result.
        # --------------------------------------------------

        return {

            "status": "success",

            "question": question,

            "answer": "\n".join(lines),

            "model": self.llm_client.model,

            "llm_status": llm_status,

            "llm_error": llm_error,

            "evidence_count": len(evidence),

            "consistent_gene_count": consistent_count,

            "other_gene_count": unverified_count,

            "other_recorded_relationship_count": (
                other_relationship_count
            ),

            "context_type": context.get(
                "context_type",
                "unknown",
            ),

            "evidence_truncated": evidence_truncated,

            "structured_evidence": extracted,

        }
