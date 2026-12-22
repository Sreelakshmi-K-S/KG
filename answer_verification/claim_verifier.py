
from __future__ import annotations

import re
from typing import Any


class ClaimVerifier:
    """Checks structured answer claims against graph evidence."""

    def _normalise(self, text: str) -> str:
        text = text.lower().replace("_", " ")
        return re.sub(r"[^a-z0-9]+", " ", text).strip()

    def _contains_term(self, line: str, term: str) -> bool:
        if not term:
            return False

        return f" {term} " in f" {line} "

    def _get_evidence_pairs(
        self,
        evidence_context: dict[str, Any],
    ) -> list[dict[str, Any]]:

        pairs = []

        for item in evidence_context.get("evidence", []):
            source = item.get("source", {}).get("name", "")
            target = item.get("target", {}).get("name", "")

            if not source or not target:
                continue

            for relationship in item.get("relationships", []):
                relationship_type = relationship.get(
                    "relationship_type", ""
                )

                if not relationship_type:
                    continue

                pairs.append({
                    "source": source,
                    "target": target,
                    "source_normalised": self._normalise(source),
                    "target_normalised": self._normalise(target),
                    "relationship_type": relationship_type,
                    "relationship_normalised": self._normalise(
                        relationship_type
                    ),
                    "validation_status": relationship.get(
                        "validation", {}
                    ).get("validation_status", "unknown"),
                })

        return pairs

    def verify(
        self,
        answer: str,
        evidence_context: dict[str, Any],
    ) -> dict[str, Any]:

        evidence_pairs = self._get_evidence_pairs(evidence_context)

        traceable = []
        untraceable = []
        checked_entries = []

        # Verify only structured relationship bullets.
        # Explanatory paragraphs are not individual relationship claims.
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

            if matches:
                traceable.append({
                    "claim": stripped,
                    "matching_evidence_count": len(matches),
                    "matching_evidence": matches,
                })
            else:
                untraceable.append(stripped)

            checked_entries.append(stripped)

        return {
            "total_checked_entries": len(checked_entries),
            "traceable_sentences": traceable,
            "untraceable_sentences": untraceable,
            "traceable_count": len(traceable),
            "untraceable_count": len(untraceable),
            "verification_scope": (
                "Only structured relationship entries are checked. "
                "An entry is traceable when its source, target and "
                "relationship type can be matched to the supplied "
                "knowledge graph evidence. Explanatory paragraphs "
                "are not counted as individual relationship claims. "
                "Traceability does not establish semantic entailment "
                "or biological correctness."
            ),
        }
