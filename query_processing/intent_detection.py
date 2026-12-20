
from __future__ import annotations

import re

from .schemas import IntentResult


# More specific patterns are evaluated before general patterns.
_PATTERNS: list[tuple[str, list[str]]] = [

    # Relationship between two or more biomedical entities.
    ("RELATIONSHIP_IDENTIFICATION", [
        r"\bhow\s+is\b.*\brelated\s+to\b",
        r"\brelationship\s+between\b",
        r"\bhow\b.*\bconnect(?:ed)?\s+to\b",
        r"\binteraction\s+between\b",
        r"\binteracts?\s+with\b",
        r"\blink(?:ed)?\s+between\b",
        r"\bassociation\s+between\b",
    ]),

    # Role or function of a biomedical entity.
    ("ENTITY_ROLE", [
        r"\bwhat\s+is\s+the\s+role\s+of\b",
        r"\brole\s+of\b",
        r"\bfunction\s+of\b",
        r"\bfunctional\s+role\s+of\b",
        r"\bwhat\s+does\b.*\bdo\b",
    ]),

    # Biological mechanisms and pathways.
    ("MECHANISM_EXPLANATION", [
        r"\bmechanisms?\b",
        r"\bbiological\s+mechanisms?\b",
        r"\bmolecular\s+mechanisms?\b",
        r"\bunderlying\s+mechanisms?\b",
        r"\bpathways?\b",
        r"\bhow\s+does\b",
        r"\bhow\s+do\b",
        r"\bcontribute\s+to\b",
        r"\bcontributes?\s+to\b",
        r"\bdrive\s+the\s+development\s+of\b",
        r"\bexplain\b.*\b(process|pathway|mechanism)\b",
    ]),

    # Finding associated biomedical entities.
    ("FIND_ASSOCIATED_ENTITIES", [
        r"\bwhich\b.*\b(associated|related|linked)\s+with\b",
        r"\bwhat\b.*\b(associated|related|linked)\s+with\b",
        r"\b(associated|related|linked)\s+(diseases|genes|proteins|drugs|chemicals)\b",
        r"\b(list|find|identify)\b.*\b(genes|proteins|diseases|chemicals|drugs)\b",
        r"\bwhich\s+(genes|proteins|diseases|chemicals|drugs)\b",
    ]),

    # Treatment-related questions.
    ("TREATMENT_INFORMATION", [
        r"\b(treat|treatment|therapy|therapeutic|drug|medication)\b",
        r"\bhow\s+is\b.*\btreated\b",
    ]),

    # Cause and risk questions.
    ("CAUSE_OR_RISK", [
        r"\b(cause|causes|caused|risk\s+factor|predispos|etiolog)\b",
        r"\bwhy\s+does\b",
        r"\bwhy\s+do\b",
        r"\bwhat\s+leads\s+to\b",
    ]),

    # Comparison questions.
    ("COMPARISON", [
        r"\bcompare\b",
        r"\bdifference\s+between\b",
        r"\bsimilarit(?:y|ies)\s+between\b",
        r"\bcompared\s+with\b",
    ]),

    # Generic definitions are evaluated last.
    ("DEFINITION", [
        r"^\s*(what\s+is|define|definition\s+of)\b",
    ]),
]


class IntentDetector:
    """Rule-based biomedical question intent detector.

    This is an interpretable baseline. Its rules should be evaluated
    against an annotated biomedical query dataset.
    """

    def predict(self, question: str) -> IntentResult:

        text = re.sub(r"\s+", " ", question.casefold()).strip()

        for intent, patterns in _PATTERNS:
            for pattern in patterns:

                if re.search(pattern, text):

                    return IntentResult(
                        intent=intent,
                        confidence=0.80,
                        method="rule_based_baseline",
                        matched_pattern=pattern,
                    )

        return IntentResult(
            intent="GENERAL_BIOMEDICAL_QUERY",
            confidence=0.40,
            method="fallback",
            matched_pattern=None,
        )
