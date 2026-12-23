
from __future__ import annotations

import re
from typing import Any


class ClaimVerifier:
    """
    Checks whether relationship claims in a generated answer can be
    traced to the supplied knowledge-graph evidence.

    Important:
    Traceability does not establish biological correctness.
    """

    RELATIONSHIP_TYPES = {
        "GENE_ASSOCIATED_WITH_GENE",
        "GENE_ASSOCIATED_WITH_DISEASE",
        "DRUG_ASSOCIATED_WITH_GENE",
        "DRUG_ASSOCIATED_WITH_DRUG",
        "TREATS",
    }

    @staticmethod
    def _normalise(value: Any) -> str:
        """Normalize text for comparison."""
        if value is None:
            return ""

        text = str(value).strip().lower()
        text = re.sub(r"\s+", " ", text)
        return text

    @staticmethod
    def _get_entity_name(value: Any) -> str:
        """Extract an entity name from a string or entity dictionary."""
        if isinstance(value, dict):
            return str(
                value.get("name")
                or value.get("id")
                or ""
            ).strip()

        if value is None:
            return ""

        return str(value).strip()

    @staticmethod
    def _get_validation_status(relationship: dict[str, Any]) -> str:
        """Extract the graph relationship validation status."""
        validation = relationship.get("validation", {})

        if isinstance(validation, dict):
            return str(
                validation.get("validation_status", "unknown")
            )

        return "unknown"

    def _get_evidence_pairs(
        self,
        evidence_context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Extract directed source-target-relationship triples
        from the evidence context.
        """

        evidence_pairs = []

        evidence_items = evidence_context.get("evidence", [])

        if not isinstance(evidence_items, list):
            return evidence_pairs

        for item in evidence_items:

            if not isinstance(item, dict):
                continue

            outer_source = self._get_entity_name(
                item.get("source")
            )

            outer_target = self._get_entity_name(
                item.get("target")
            )

            relationships = item.get("relationships", [])

            if not isinstance(relationships, list):
                continue

            for relationship in relationships:

                if not isinstance(relationship, dict):
                    continue

                source = (
                    self._get_entity_name(relationship.get("source"))
                    or outer_source
                )

                target = (
                    self._get_entity_name(relationship.get("target"))
                    or outer_target
                )

                relationship_type = str(
                    relationship.get("relationship_type")
                    or relationship.get("type")
                    or ""
                ).strip()

                if not source or not target or not relationship_type:
                    continue

                evidence_pairs.append({
                    "source": source,
                    "target": target,
                    "relationship_type": relationship_type,
                    "source_normalised": self._normalise(source),
                    "target_normalised": self._normalise(target),
                    "relationship_normalised": self._normalise(
                        relationship_type
                    ),
                    "validation_status": self._get_validation_status(
                        relationship
                    ),
                })

        return evidence_pairs

    @staticmethod
    def _extract_field(
        line: str,
        field_name: str,
    ) -> str | None:
        """
        Extract a field from a pipe-separated relationship record.

        Example:
        Source: gastric carcinoma | Target: fas |
        Relationship: DRUG_ASSOCIATED_WITH_GENE
        """

        pattern = (
            rf"(?:^|\|)\s*{re.escape(field_name)}\s*:\s*"
            rf"(.*?)\s*(?=\||$)"
        )

        match = re.search(pattern, line, flags=re.IGNORECASE)

        if match:
            return match.group(1).strip()

        return None

    def _classify_incomplete_bullet(
        self,
        line: str,
    ) -> dict[str, Any]:
        """
        Classify relationship bullets.

        Arrow format:
        - gastric carcinoma -> fas (DRUG_ASSOCIATED_WITH_GENE)

        Incomplete format:
        - fas (DRUG_ASSOCIATED_WITH_GENE)
        """

        text = re.sub(r"^\s*[-*]\s*", "", line).strip()

        if not text:
            return {
                "claim": line,
                "claim_type": "narrative",
                "missing_fields": [],
            }

        # Complete relationship bullet with an arrow.
        match = re.match(
            r"^(.*?)\s*(?:->|→)\s*(.*?)\s*"
            r"\(([A-Z][A-Z0-9_]+)\)\s*$",
            text,
        )

        if match:

            source = match.group(1).strip()
            target = match.group(2).strip()
            relationship_type = match.group(3).strip().upper()

            if relationship_type not in self.RELATIONSHIP_TYPES:
                return {
                    "claim": line,
                    "claim_type": "narrative",
                    "missing_fields": [],
                }

            if source and target:
                return {
                    "claim": line,
                    "claim_type": "complete_relationship",
                    "source": source,
                    "target": target,
                    "relationship_type": relationship_type,
                    "missing_fields": [],
                }

        # Relationship bullet without an arrow/source.
        match = re.match(
            r"^(.*?)\s*\(([A-Z][A-Z0-9_]+)\)\s*$",
            text,
        )

        if match:

            target = match.group(1).strip()
            relationship_type = match.group(2).strip().upper()

            if (
                relationship_type in self.RELATIONSHIP_TYPES
                and target
            ):
                return {
                    "claim": line,
                    "claim_type": "incomplete_relationship",
                    "target": target,
                    "relationship_type": relationship_type,
                    "missing_fields": ["source"],
                    "reason": (
                        "The relationship bullet does not specify its "
                        "source entity, so its directed relationship "
                        "cannot be verified."
                    ),
                }

        return {
            "claim": line,
            "claim_type": "narrative",
            "missing_fields": [],
        }

    def verify(
        self,
        answer: str,
        evidence_context: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Verify complete relationship claims against graph evidence.

        Complete claims are classified as traceable when a matching
        directed relationship exists in the supplied evidence.

        The validation status is preserved separately. A traceable
        relationship may still be biologically unverified.
        """

        evidence_pairs = self._get_evidence_pairs(evidence_context)

        traceable = []
        untraceable = []
        incomplete = []
        narrative = []

        for line in answer.splitlines():

            stripped = line.strip()

            if not stripped:
                continue

            # First, try the structured pipe-separated format.
            source = self._extract_field(stripped, "Source")
            target = self._extract_field(stripped, "Target")
            rel_type = self._extract_field(
                stripped,
                "Relationship",
            )

            # If structured fields are absent, check arrow bullets.
            if not (source and target and rel_type):

                classification = self._classify_incomplete_bullet(
                    stripped
                )

                if classification["claim_type"] == "complete_relationship":

                    source = classification["source"]
                    target = classification["target"]
                    rel_type = classification["relationship_type"]

                elif classification["claim_type"] == "incomplete_relationship":

                    incomplete.append(classification)
                    continue

                else:

                    if stripped.startswith(("-", "*")):
                        narrative.append(classification)

                    continue

            source_norm = self._normalise(source)
            target_norm = self._normalise(target)
            type_norm = self._normalise(rel_type)

            matches = [
                pair
                for pair in evidence_pairs
                if pair["source_normalised"] == source_norm
                and pair["target_normalised"] == target_norm
                and pair["relationship_normalised"] == type_norm
            ]

            statuses = sorted({
                str(pair["validation_status"])
                for pair in matches
            })

            result = {
                "claim": stripped,
                "source": source,
                "target": target,
                "relationship_type": rel_type,
                "matching_evidence_count": len(matches),
                "validation_statuses": statuses,
            }

            if matches:

                traceable.append({
                    **result,
                    "matching_evidence": matches,
                })

            else:

                untraceable.append(result)

        return {
            "total_checked_entries": (
                len(traceable) + len(untraceable)
            ),

            "traceable_sentences": traceable,
            "traceable_count": len(traceable),

            "untraceable_sentences": untraceable,
            "untraceable_count": len(untraceable),

            "incomplete_relationship_claims": incomplete,
            "incomplete_relationship_count": len(incomplete),

            "narrative_entries": narrative,
            "narrative_count": len(narrative),

            "ignored_narrative_entries": [],
            "ignored_narrative_count": 0,

            "evidence_pair_count": len(evidence_pairs),

            "verification_scope": (
                "Complete directed source-target-relationship claims "
                "are matched against supplied graph evidence. "
                "Incomplete relationship bullets are identified "
                "separately. Traceability does not establish semantic "
                "entailment or biological correctness."
            ),
        }
