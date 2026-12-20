
from __future__ import annotations

import re

from .schemas import ComplexityResult, EntityMention, IntentResult


class QueryComplexityAnalyzer:
    """Estimate biomedical retrieval complexity using linguistic signals.

    The estimate is preliminary. Actual traversal depth must be
    determined by the graph-aware adaptive retrieval component.
    """

    MULTI_HOP_PATTERNS = (
        r"\bthrough\b",
        r"\bvia\b",
        r"\bintermediate\b",
        r"\bmechanisms?\b",
        r"\bbiological\s+mechanisms?\b",
        r"\bmolecular\s+mechanisms?\b",
        r"\bunderlying\s+mechanisms?\b",
        r"\bpathways?\b",
        r"\bchain\s+of\b",
        r"\bconnect(?:ed)?\s+.*\bthrough\b",
        r"\bfrom\b.*\bto\b.*\bthrough\b",
        r"\bcontribute\s+to\b",
        r"\bcontributes\s+to\b",
    )

    RELATIONSHIP_INTENTS = {
        "MECHANISM_EXPLANATION",
        "RELATIONSHIP_IDENTIFICATION",
        "COMPARISON",
        "ENTITY_ROLE",
        "CAUSE_OR_RISK",
    }

    def __init__(self, settings: dict | None = None):
        self.settings = settings or {}

    def analyze(
        self,
        question: str,
        entities: list[EntityMention],
        intent: IntentResult,
    ) -> ComplexityResult:

        text = question.casefold()

        reasons: list[str] = []

        entity_count = len(entities)

        multi_hop_signal = any(
            re.search(pattern, text)
            for pattern in self.MULTI_HOP_PATTERNS
        )

        relationship_intent = (
            intent.intent in self.RELATIONSHIP_INTENTS
        )

        if multi_hop_signal:
            reasons.append(
                "Question contains biological mechanism, pathway, "
                "or intermediate-step signals."
            )

        if entity_count >= 2:
            reasons.append(
                "Two or more recognized entity mentions were detected."
            )

        if relationship_intent:
            reasons.append(
                f"Intent {intent.intent} may require relationship traversal."
            )

        # Potential multi-hop retrieval.
        if multi_hop_signal or (
            entity_count >= 2 and relationship_intent
        ):

            level = "POTENTIALLY_MULTI_HOP"

            hops = int(
                self.settings.get("multi_hop_hint", 3)
            )

        # Relationship or role questions with limited entity evidence.
        elif relationship_intent:

            level = "LIKELY_SINGLE_HOP_OR_LOOKUP"

            hops = int(
                self.settings.get("default_max_hops", 1)
            )

        # Lookup and entity discovery questions.
        elif intent.intent in {
            "FIND_ASSOCIATED_ENTITIES",
            "DEFINITION",
            "TREATMENT_INFORMATION",
        }:

            level = "LIKELY_SINGLE_HOP_OR_LOOKUP"

            hops = int(
                self.settings.get("default_max_hops", 1)
            )

        else:

            level = "UNDETERMINED"

            hops = int(
                self.settings.get("default_max_hops", 1)
            )

            reasons.append(
                "Insufficient linguistic evidence to estimate traversal depth."
            )

        # Enforce configured traversal limits.
        cap = int(
            self.settings.get("max_hops_cap", 5)
        )

        hops = max(1, min(hops, cap))

        return ComplexityResult(
            level=level,
            suggested_max_hops=hops,
            reasons=reasons,
            requires_graph_assessment=True,
        )
