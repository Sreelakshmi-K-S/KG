
from __future__ import annotations

from typing import Any

from .llm_client import OllamaClient
from .prompt_builder import PromptBuilder


class BiomedicalAnswerGenerator:
    """
    Generates biomedical answers using structured knowledge
    graph evidence and a local LLM.
    """

    def __init__(
        self,
        model: str = "llama3.2:3b",
    ) -> None:

        self.llm_client = OllamaClient(model=model)
        self.prompt_builder = PromptBuilder()

    def generate(
        self,
        context: dict[str, Any],
    ) -> dict[str, Any]:

        evidence = context.get("evidence", [])

        if not evidence:
            return {
                "status": "insufficient_evidence",
                "question": context.get("original_question", ""),
                "answer": (
                    "The knowledge graph did not provide "
                    "sufficient evidence to answer this question."
                ),
                "evidence_count": 0,
            }

        # Extract structured graph relationships.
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

        # Generate a concise explanation using the local LLM.
        prompt = self.prompt_builder.build(context)

        explanation = self.llm_client.generate(
            prompt=prompt,
            temperature=0.2,
        )

        # Construct the answer using structured graph records.
        lines = [
            "Direct answer:",
            "",
            "Structurally consistent gene-disease associations:",
            "",
        ]

        for item in consistent_genes:
            lines.append(
                f"- Disease: {item['associated_disease']} | "
                f"Gene: {item['gene']} | "
                f"Relationship: {item['relationship_type']} | "
                f"Status: {item['validation_status']} | "
                f"Evidence count: {item['evidence_count']}"
            )

        if not consistent_genes:
            lines.append(
                "No matching structurally consistent records "
                "were extracted."
            )

        # Canonical disease-gene relationships with other statuses.
        lines.extend([
            "",
            "Other gene-disease associations requiring caution:",
            "",
        ])

        for item in other_genes:
            lines.append(
                f"- Disease: {item['associated_disease']} | "
                f"Gene: {item['gene']} | "
                f"Relationship: {item['relationship_type']} | "
                f"Status: {item['validation_status']} | "
                f"Evidence count: {item['evidence_count']}"
            )

        if not other_genes:
            lines.append(
                "No additional canonical gene-disease records "
                "were extracted."
            )

        # Other relationship types are kept separate.
        lines.extend([
            "",
            "Other recorded relationship types:",
            "",
        ])

        for item in other_relationships:
            lines.append(
                f"- Source: {item['associated_disease']} | "
                f"Target: {item['gene']} | "
                f"Relationship: {item['relationship_type']} | "
                f"Status: {item['validation_status']} | "
                f"Evidence count: {item['evidence_count']}"
            )

        if not other_relationships:
            lines.append(
                "No other relationship types were extracted "
                "for Disease-to-Gene records."
            )

        # Add the LLM-generated explanation.
        if explanation:
            lines.extend([
                "",
                "Evidence interpretation:",
                explanation.strip(),
            ])

        # Add evidence limitations.
        lines.extend([
            "",
            "Evidence limitations:",
            (
                "The answer is based on the records included "
                "in the constructed evidence context."
            ),
        ])

        if context.get("evidence_truncated", False):
            lines.append(
                "The evidence context was truncated. Therefore, "
                "the displayed records may not represent all "
                "available knowledge graph evidence."
            )

        return {
            "status": "success",
            "question": context.get("original_question", ""),
            "answer": "\n".join(lines),
            "model": self.llm_client.model,
            "evidence_count": len(evidence),
            "consistent_gene_count": len(consistent_genes),
            "other_gene_count": len(other_genes),
            "other_recorded_relationship_count": len(
                other_relationships
            ),
            "context_type": context.get(
                "context_type", "unknown"
            ),
            "evidence_truncated": context.get(
                "evidence_truncated", False
            ),
        }
