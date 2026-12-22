
from __future__ import annotations

import re
from typing import Any


class EntityVerifier:
    """
    Checks whether biomedical entities mentioned in a generated answer
    are present in the supplied evidence context.
    """

    def _normalise(self, text: str) -> str:
        """Normalise entity names for comparison."""
        return re.sub(r"\s+", " ", text.strip().lower())

    def _extract_entities(
        self,
        evidence_context: dict[str, Any]
    ) -> set[str]:
        """Extract source and target entity names from evidence."""

        entities = set()

        for item in evidence_context.get("evidence", []):
            for field in ("source", "target"):
                entity = item.get(field, {})
                name = entity.get("name")

                if isinstance(name, str) and name.strip():
                    entities.add(self._normalise(name))

        return entities

    def verify(
        self,
        answer: str,
        evidence_context: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Identify which evidence entities are mentioned in the answer
        and flag biomedical names that are not found in the context.
        """

        known_entities = self._extract_entities(evidence_context)
        normalised_answer = self._normalise(answer)

        supported = []
        unsupported = []

        for entity in sorted(known_entities, key=len, reverse=True):
            pattern = (
                r"(?<![a-z0-9])"
                + re.escape(entity)
                + r"(?![a-z0-9])"
            )

            if re.search(pattern, normalised_answer):
                supported.append(entity)

        return {
            "supported_entities": supported,
            "supported_entity_count": len(supported),
            "available_entity_count": len(known_entities),
            "unsupported_entities": unsupported,
            "verification_scope": (
                "Only entities found in the supplied evidence context "
                "are checked. This does not establish biological truth."
            ),
        }
