
from __future__ import annotations

from collections import OrderedDict
from typing import Any


class PromptBuilder:
    """Builds concise, evidence-grounded biomedical prompts."""

    def _extract_gene_evidence(
        self,
        evidence: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, Any]]]:

        consistent: OrderedDict[str, dict[str, Any]] = OrderedDict()
        unverified: OrderedDict[str, dict[str, Any]] = OrderedDict()
        other: OrderedDict[str, dict[str, Any]] = OrderedDict()

        for item in evidence:

            relationships = item.get("relationships", [])

            if not isinstance(relationships, list):
                continue

            for rel in relationships:

                if not isinstance(rel, dict):
                    continue

                rel_type = str(
                    rel.get("relationship_type", "")
                ).upper()

                source = str(rel.get("source", "")).strip()
                target = str(rel.get("target", "")).strip()

                validation = rel.get("validation", {})

                if not isinstance(validation, dict):
                    validation = {}

                status = str(
                    validation.get(
                        "validation_status",
                        "unverified",
                    )
                ).lower()

                if not source or not target:
                    continue

                if rel_type == "GENE_ASSOCIATED_WITH_DISEASE":

                    record = {
                        "gene": source,
                        "associated_disease": target,
                        "relationship_type": rel_type,
                        "evidence_count": rel.get(
                            "evidence_count", 0
                        ),
                        "validation_status": status,
                    }

                    key = f"{source.lower()}|{target.lower()}"

                    destination = (
                        consistent
                        if status == "consistent"
                        else unverified
                    )

                else:

                    record = {
                        "source": source,
                        "target": target,
                        "relationship_type": rel_type,
                        "evidence_count": rel.get(
                            "evidence_count", 0
                        ),
                        "validation_status": status,
                    }

                    key = (
                        f"{source.lower()}|"
                        f"{target.lower()}|{rel_type}"
                    )

                    destination = other

                if key not in destination:
                    destination[key] = record

                else:
                    destination[key]["evidence_count"] = max(
                        destination[key]["evidence_count"],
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
                other.values()
            ),
        }

    def build(self, context: dict[str, Any]) -> str:

        question = context.get(
            "question",
            context.get("original_question", ""),
        )

        evidence = context.get("evidence", [])

        extracted = self._extract_gene_evidence(evidence)

        consistent = extracted[
            "consistent_gene_associations"
        ]

        unverified = extracted[
            "other_gene_associations"
        ]

        other = extracted[
            "other_recorded_relationships"
        ]

        # Limit the LLM explanation input to relevant,
        # concise records. Python retains the complete lists.
        gene_records = consistent[:40]
        other_records = other[:15]

        gene_text = "\n".join(
            f"- {r['gene']} -> {r['associated_disease']}"
            for r in gene_records
        ) or "No consistent gene-disease records."

        other_text = "\n".join(
            f"- {r['source']} -> {r['target']} "
            f"({r['relationship_type']})"
            for r in other_records
        ) or "No other relationship records."

        return f"""
You are a biomedical research assistant.

Answer the actual user question below.

USER QUESTION:
{question}

RETRIEVED GRAPH EVIDENCE:

Consistent gene-disease associations: {len(consistent)}
Unverified gene-disease associations: {len(unverified)}
Other recorded relationships: {len(other)}

Gene-disease examples:
{gene_text}

Other relationship examples:
{other_text}

STRICT INSTRUCTIONS:

1. Address the user's actual question directly.
2. Use only the supplied graph evidence.
3. Do not invent genes, pathways, mechanisms or relationships.
4. Do not invent numerical counts.
5. Python has calculated the exact record counts. Do not replace
   these counts with your own estimates.
6. Distinguish gene-disease associations from other relationships.
7. Do not assume every entity in a gene-gene relationship
   is biologically a gene.
8. Do not interpret structural validation as proof of biology.
9. If pathways or molecular mechanisms are not explicitly
   supported, say that the retrieved evidence does not establish them.
10. Keep the explanation concise and scientifically cautious.
11. Do not say the user's question is unclear.

Use these sections:

1. Direct Answer
2. Gene-Disease Associations
3. Other Molecular Relationships
4. Biological Interpretation
5. Evidence Limitations

Do not repeat the entire relationship list. Python provides
the complete structured relationship records separately.
"""
