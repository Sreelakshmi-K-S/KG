
from __future__ import annotations

import json
from typing import Any


class PromptBuilder:
    """Builds compact, evidence-grounded biomedical prompts."""

    def _extract_gene_evidence(
        self,
        evidence: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, Any]]]:

        consistent: dict[str, dict[str, Any]] = {}
        unverified: dict[str, dict[str, Any]] = {}
        other_relationships: dict[str, dict[str, Any]] = {}

        for item in evidence:
            source = item.get("source", {})
            target = item.get("target", {})

            source_name = source.get("name", "")
            target_name = target.get("name", "")

            source_labels = {
                str(x).lower()
                for x in source.get("labels", [])
            }
            target_labels = {
                str(x).lower()
                for x in target.get("labels", [])
            }

            # This extraction currently focuses on records
            # with a Disease source and Gene target.
            if "disease" not in source_labels:
                continue

            if "gene" not in target_labels:
                continue

            for rel in item.get("relationships", []):
                relationship_type = rel.get(
                    "relationship_type", "UNKNOWN"
                )

                validation = rel.get("validation", {})
                status = validation.get(
                    "validation_status", "unknown"
                )

                record = {
                    "gene": target_name,
                    "associated_disease": source_name,
                    "relationship_type": relationship_type,
                    "evidence_count": rel.get(
                        "evidence_count", 0
                    ),
                    "validation_status": status,
                }

                entity_key = (
                    target.get("id")
                    or target_name.strip().lower()
                )

                if not entity_key:
                    continue

                if relationship_type == (
                    "GENE_ASSOCIATED_WITH_DISEASE"
                ):
                    destination = (
                        consistent
                        if status == "consistent"
                        else unverified
                    )

                    if entity_key not in destination:
                        destination[entity_key] = record
                    else:
                        destination[entity_key]["evidence_count"] = max(
                            destination[entity_key]["evidence_count"],
                            record["evidence_count"],
                        )

                else:
                    # Preserve other relationship types separately.
                    # Do not label them as canonical disease-gene
                    # associations.
                    relationship_key = (
                        f"{entity_key}|{relationship_type}"
                    )

                    if relationship_key not in other_relationships:
                        other_relationships[relationship_key] = record
                    else:
                        other_relationships[
                            relationship_key
                        ]["evidence_count"] = max(
                            other_relationships[
                                relationship_key
                            ]["evidence_count"],
                            record["evidence_count"],
                        )

        return {
            "consistent_gene_associations": list(
                consistent.values()
            ),
            "other_gene_associations": list(
                unverified.values()
            ),
            "other_recorded_relationships": list(
                other_relationships.values()
            ),
        }

    def build(
        self,
        context: dict[str, Any],
    ) -> str:

        question = context.get("original_question", "")
        evidence = context.get("evidence", [])

        if not question:
            raise ValueError("Original question is missing.")

        if not isinstance(evidence, list):
            raise ValueError("Evidence must be a list.")

        extracted = self._extract_gene_evidence(evidence)

        evidence_summary = {
            "question": question,
            "consistent_gene_association_count": len(
                extracted["consistent_gene_associations"]
            ),
            "other_gene_association_count": len(
                extracted["other_gene_associations"]
            ),
            "other_recorded_relationship_count": len(
                extracted["other_recorded_relationships"]
            ),
            "included_evidence_count": len(evidence),
            "total_available_evidence": context.get(
                "total_available_evidence", len(evidence)
            ),
            "evidence_truncated": context.get(
                "evidence_truncated", False
            ),
        }

        evidence_text = json.dumps(
            evidence_summary,
            indent=2,
            ensure_ascii=False,
        )

        return f"""
You are a biomedical knowledge graph question-answering assistant.

QUESTION:
{question}

EVIDENCE SUMMARY:
{evidence_text}

TASK:

Write a short explanatory paragraph about the available
knowledge graph evidence.

Do not generate or repeat a gene list. The gene list is
constructed separately from structured graph records.

Explain that structurally consistent means the graph
relationship passed structural validation rules. It does
not establish biological truth.

Do not interpret evidence counts as independent studies.
Do not invent biomedical mechanisms, clinical facts, or
relationships.

If the evidence is truncated, explain that the answer
covers only the included records and may not be exhaustive.

Return only the short explanatory paragraph.
""".strip()
