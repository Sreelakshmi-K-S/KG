
from __future__ import annotations

from typing import Any


class RelationshipValidator:
    """
    Validates relationship categories against endpoint entity labels.

    Validation outcomes:

    1. consistent:
       The actual source-to-target labels match the expected
       directed relationship pattern.

    2. dataset_observed_unverified:
       The directed combination occurs in the original dataset,
       but is outside the strict expected pattern.

    3. potential_label_mismatch:
       The directed combination was not found in the observed
       dataset schema.

    Original graph relationships are never modified or deleted.

    Dataset occurrence and structural consistency do not prove
    biomedical correctness.
    """

    EXPECTED_LABELS = {
        "GENE_ASSOCIATED_WITH_GENE": {
            ("Gene", "Gene"),
        },
        "GENE_ASSOCIATED_WITH_DISEASE": {
            ("Gene", "Disease"),
        },
        "DRUG_ASSOCIATED_WITH_GENE": {
            ("Drug", "Gene"),
            ("Drug", "Target"),
        },
        "DRUG_ASSOCIATED_WITH_DRUG": {
            ("Drug", "Drug"),
        },
        "TREATS": {
            ("Drug", "Disease"),
        },
    }

    # Directed endpoint combinations observed in the original
    # train.tsv, dev.tsv and test.tsv files.
    #
    # These indicate dataset occurrence, not biological truth.

    DATASET_OBSERVED_LABELS = {
        "GENE_ASSOCIATED_WITH_GENE": {
            ("Gene", "Gene"),
            ("Gene", "Disease"),
            ("Disease", "Gene"),
            ("Disease", "Disease"),
            ("Disease", "Drug"),
            ("Disease", "Target"),
            ("Drug", "Disease"),
            ("Drug", "Drug"),
            ("Drug", "Gene"),
            ("Drug", "Target"),
            ("Gene", "Drug"),
            ("Gene", "Target"),
            ("Target", "Disease"),
            ("Target", "Drug"),
            ("Target", "Gene"),
            ("Target", "Target"),
        },

        "GENE_ASSOCIATED_WITH_DISEASE": {
            ("Gene", "Disease"),
            ("Disease", "Disease"),
            ("Drug", "Disease"),
            ("Target", "Disease"),
        },

        "DRUG_ASSOCIATED_WITH_GENE": {
            ("Drug", "Gene"),
            ("Drug", "Target"),
            ("Drug", "Disease"),
            ("Drug", "Drug"),
            ("Disease", "Disease"),
            ("Disease", "Drug"),
            ("Disease", "Gene"),
            ("Disease", "Target"),
            ("Target", "Disease"),
            ("Target", "Drug"),
            ("Target", "Gene"),
            ("Target", "Target"),
        },

        "DRUG_ASSOCIATED_WITH_DRUG": {
            ("Drug", "Drug"),
            ("Drug", "Disease"),
            ("Drug", "Target"),
            ("Disease", "Disease"),
            ("Disease", "Drug"),
            ("Target", "Drug"),
            ("Target", "Target"),
        },

        "TREATS": {
            ("Drug", "Disease"),
            ("Disease", "Disease"),
            ("Target", "Disease"),
        },
    }

    @staticmethod
    def _get_entity_types(labels: list[str]) -> list[str]:
        """Remove the common Entity label."""

        return [
            str(label)
            for label in labels
            if label != "Entity"
        ]

    def validate_relationship(
        self,
        relationship: dict[str, Any],
        source_labels: list[str],
        target_labels: list[str],
    ) -> dict[str, Any]:

        category = relationship.get("relationship_type")

        expected = self.EXPECTED_LABELS.get(category)
        observed = self.DATASET_OBSERVED_LABELS.get(category)

        if expected is None or observed is None:
            return {
                "is_valid": None,
                "validation_status": "unknown_relationship_category",
                "reason": (
                    "No validation rule or dataset schema available."
                ),
                "relationship_category": category,
                "source_labels": source_labels,
                "target_labels": target_labels,
                "actual_pairs": [],
            }

        source_types = self._get_entity_types(source_labels)
        target_types = self._get_entity_types(target_labels)

        actual_pairs = {
            (source_type, target_type)
            for source_type in source_types
            for target_type in target_types
        }

        # IMPORTANT:
        # Do not reverse the endpoint pairs.
        # Neo4j relationship direction must be respected.

        matching_expected = actual_pairs & expected
        matching_observed = actual_pairs & observed

        if matching_expected:
            status = "consistent"
            is_valid = True

            reason = (
                "Actual source-to-target endpoint labels match "
                "the expected directed structural relationship pattern."
            )

        elif matching_observed:
            status = "dataset_observed_unverified"
            is_valid = None

            reason = (
                "This directed endpoint combination occurs in the "
                "original dataset but is outside the strict expected "
                "relationship pattern."
            )

        else:
            status = "potential_label_mismatch"
            is_valid = False

            reason = (
                "This directed endpoint combination was not found "
                "in the observed original dataset schema."
            )

        return {
            "is_valid": is_valid,
            "validation_status": status,
            "reason": reason,
            "relationship_category": category,
            "source_labels": source_labels,
            "target_labels": target_labels,
            "actual_pairs": [
                list(pair)
                for pair in sorted(actual_pairs)
            ],
        }
