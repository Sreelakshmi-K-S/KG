
from __future__ import annotations

import re
from typing import Any


class RelationshipVerifier:
    """Verifies structured answer relationships against graph evidence."""

    def _normalise(self, text: str) -> str:
        text = str(text).lower().replace("_", " ")
        return re.sub(r"[^a-z0-9]+", " ", text).strip()

    def _get_evidence_pairs(
        self,
        evidence_context: dict[str, Any],
    ) -> list[dict[str, Any]]:

        pairs = []

        for item in evidence_context.get("evidence", []):

            outer_source = item.get("source", {})
            outer_target = item.get("target", {})

            if isinstance(outer_source, dict):
                outer_source = outer_source.get("name", "")

            if isinstance(outer_target, dict):
                outer_target = outer_target.get("name", "")

            for rel in item.get("relationships", []):

                source = rel.get("source") or outer_source
                target = rel.get("target") or outer_target

                if isinstance(source, dict):
                    source = source.get("name", "")

                if isinstance(target, dict):
                    target = target.get("name", "")

                rel_type = rel.get("relationship_type", "")

                if not source or not target or not rel_type:
                    continue

                validation = rel.get("validation", {})

                if not isinstance(validation, dict):
                    validation = {}

                pairs.append({
                    "source": str(source),
                    "target": str(target),
                    "relationship_type": str(rel_type),
                    "source_normalised": self._normalise(source),
                    "target_normalised": self._normalise(target),
                    "relationship_normalised": self._normalise(rel_type),
                    "validation_status": validation.get(
                        "validation_status", "unknown"
                    ),
                })

        return pairs

    def verify(
        self,
        answer: str,
        evidence_context: dict[str, Any],
        structured_evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        evidence_pairs = self._get_evidence_pairs(evidence_context)

        if structured_evidence is None:
            structured_evidence = {}

        # Collect deterministic Python-generated records.
        answer_records = []

        for group in (
            "consistent_gene_associations",
            "other_gene_associations",
            "other_recorded_relationships",
        ):

            for item in structured_evidence.get(group, []):

                if group in (
                    "consistent_gene_associations",
                    "other_gene_associations",
                ):
                    source = item.get("gene", "")
                    target = item.get("associated_disease", "")
                else:
                    source = item.get("source", "")
                    target = item.get("target", "")

                rel_type = item.get("relationship_type", "")

                if not source or not target or not rel_type:
                    continue

                answer_records.append({
                    "source": str(source),
                    "target": str(target),
                    "relationship_type": str(rel_type),
                    "group": group,
                })

        supported = []
        unverified = []
        unmatched = []

        for record in answer_records:

            source_norm = self._normalise(record["source"])
            target_norm = self._normalise(record["target"])
            type_norm = self._normalise(record["relationship_type"])

            matches = [
                pair for pair in evidence_pairs
                if pair["source_normalised"] == source_norm
                and pair["target_normalised"] == target_norm
                and pair["relationship_normalised"] == type_norm
            ]

            if not matches:

                unmatched.append(record)
                continue

            statuses = sorted({
                str(pair["validation_status"])
                for pair in matches
            })

            result = {
                **record,
                "validation_statuses": statuses,
                "matching_evidence_count": len(matches),
            }

            if "consistent" in statuses:
                supported.append(result)
            else:
                unverified.append(result)

        return {
            "supported_relationships": supported,
            "supported_relationship_count": len(supported),
            "unverified_relationships": unverified,
            "unverified_relationship_count": len(unverified),
            "unmatched_relationship_entries": unmatched,
            "unmatched_relationship_count": len(unmatched),
            "total_answer_relationship_entries": len(answer_records),
            "evidence_pair_count": len(evidence_pairs),
            "verification_scope": (
                "Python-generated structured relationship records "
                "are matched against supplied graph evidence using "
                "directed source, target and relationship type. "
                "Structural traceability does not establish "
                "biological correctness."
            ),
        }
