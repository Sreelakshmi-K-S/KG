
from __future__ import annotations

import re
from typing import Any


class RelationshipVerifier:
    """Checks each answer relationship entry against graph evidence."""

    def _normalise(self, text: str) -> str:
        text = text.lower().replace("_", " ")
        return re.sub(r"[^a-z0-9]+", " ", text).strip()

    def _contains_term(self, line: str, term: str) -> bool:
        """Check a complete normalised term, avoiding partial-name matches."""
        if not term:
            return False

        padded_line = f" {line} "
        padded_term = f" {term} "

        return padded_term in padded_line

    def verify(
        self,
        answer: str,
        evidence_context: dict[str, Any],
    ) -> dict[str, Any]:

        evidence_pairs = []

        for item in evidence_context.get("evidence", []):
            source = item.get("source", {}).get("name", "")
            target = item.get("target", {}).get("name", "")

            for relationship in item.get("relationships", []):
                rel_type = relationship.get("relationship_type", "")

                validation = relationship.get("validation", {})
                status = validation.get(
                    "validation_status", "unknown"
                )

                if source and target and rel_type:
                    evidence_pairs.append({
                        "source": source,
                        "target": target,
                        "source_normalised": self._normalise(source),
                        "target_normalised": self._normalise(target),
                        "relationship_type": rel_type,
                        "relationship_normalised": self._normalise(
                            rel_type
                        ),
                        "validation_status": status,
                    })

        supported = []
        unverified = []
        unmatched = []

        # Each answer bullet is counted exactly once.
        for line in answer.splitlines():
            stripped = line.strip()

            if not stripped.startswith("- "):
                continue

            normalised_line = self._normalise(stripped)

            matches = []

            for pair in evidence_pairs:
                if (
                    self._contains_term(
                        normalised_line,
                        pair["source_normalised"],
                    )
                    and self._contains_term(
                        normalised_line,
                        pair["target_normalised"],
                    )
                    and self._contains_term(
                        normalised_line,
                        pair["relationship_normalised"],
                    )
                ):
                    matches.append(pair)

            if not matches:
                unmatched.append(stripped)
                continue

            # Remove duplicate evidence matches for this answer entry.
            unique_matches = {}

            for pair in matches:
                key = (
                    pair["source_normalised"],
                    pair["target_normalised"],
                    pair["relationship_normalised"],
                    pair["validation_status"],
                )
                unique_matches[key] = pair

            matches = list(unique_matches.values())

            statuses = {
                pair["validation_status"] for pair in matches
            }

            record = {
                "answer_entry": stripped,
                "source": matches[0]["source"],
                "target": matches[0]["target"],
                "relationship_type": matches[0]["relationship_type"],
                "validation_statuses": sorted(statuses),
                "matching_evidence_count": len(matches),
            }

            # Count the answer entry once, even if several evidence
            # records match it.
            if "consistent" in statuses:
                supported.append(record)
            else:
                unverified.append(record)

        return {
            "supported_relationships": supported,
            "supported_relationship_count": len(supported),
            "unverified_relationships": unverified,
            "unverified_relationship_count": len(unverified),
            "unmatched_relationship_entries": unmatched,
            "unmatched_relationship_count": len(unmatched),
            "total_answer_relationship_entries": (
                len(supported) + len(unverified) + len(unmatched)
            ),
            "verification_scope": (
                "Each structured answer relationship entry is counted "
                "once. Matching is based on source, target and "
                "relationship type. Consistency indicates structural "
                "validation and traceability, not biological truth."
            ),
        }
