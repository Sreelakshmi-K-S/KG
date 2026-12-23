
from __future__ import annotations

from typing import Any

from .entity_verifier import EntityVerifier
from .relationship_verifier import RelationshipVerifier
from .claim_verifier import ClaimVerifier


class AnswerValidator:
    """Combines entity, relationship and claim traceability checks."""

    def __init__(self):
        self.entity_verifier = EntityVerifier()
        self.relationship_verifier = RelationshipVerifier()
        self.claim_verifier = ClaimVerifier()

    def validate(
        self,
        generated_answer: dict[str, Any],
        evidence_context: dict[str, Any],
    ) -> dict[str, Any]:

        answer = generated_answer.get("answer", "")

        if not answer.strip():
            return {
                "status": "failed",
                "reason": "Generated answer is empty.",
            }

        # Obtain deterministic Python-generated evidence.
        structured_evidence = generated_answer.get(
            "structured_evidence",
            {},
        )

        if not isinstance(structured_evidence, dict):
            structured_evidence = {}

        # Entity verification.
        entity_result = self.entity_verifier.verify(
            answer,
            evidence_context,
        )

        # Relationship verification using structured evidence.
        relationship_result = self.relationship_verifier.verify(
            answer,
            evidence_context,
            structured_evidence,
        )

        # Claim verification remains separate.
        claim_result = self.claim_verifier.verify(
            answer,
            evidence_context,
        )

        return {
            "status": "completed",
            "question": generated_answer.get("question", ""),
            "entity_verification": entity_result,
            "relationship_verification": relationship_result,
            "claim_verification": claim_result,
            "verification_warning": (
                "Completed checks indicate evidence traceability only. "
                "They do not guarantee biomedical correctness."
            ),
        }
