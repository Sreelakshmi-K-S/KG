
from __future__ import annotations

from typing import Any


class RelationshipValidator:
    """
    Validates relationship categories against endpoint entity labels.

    Three outcomes are distinguished:

    1. consistent:
       Matches the expected structural relationship pattern.

    2. dataset_observed_unverified:
       The combination occurs in the original MKG-GC dataset,
       but is outside the strict expected pattern.

    3. potential_label_mismatch:
       The combination was not found in the observed dataset schema.

    Original graph relationships are never modified or deleted.

    Dataset-observed combinations are not automatically considered
    biologically correct.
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

    # Endpoint combinations observed in the original
    # train.tsv, dev.tsv and test.tsv files.
    #
    # These combinations are evidence of dataset occurrence,
    # not proof of biomedical correctness.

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
            label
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
                "reason": "No validation rule or dataset schema available.",
                "relationship_category": category,
                "source_labels": source_labels,
                "target_labels": target_labels,
            }

        source_types = self._get_entity_types(source_labels)
        target_types = self._get_entity_types(target_labels)

        actual_pairs = {
            (source_type, target_type)
            for source_type in source_types
            for target_type in target_types
        }

        # Graph retrieval can traverse relationships in either
        # direction, so check both endpoint orientations.
        expected_pairs = (
            expected
            | {(target, source) for source, target in expected}
        )

        observed_pairs = (
            observed
            | {(target, source) for source, target in observed}
        )

        if actual_pairs & expected_pairs:
            status = "consistent"
            is_valid = True
            reason = (
                "Endpoint labels match the expected "
                "structural relationship pattern."
            )

        elif actual_pairs & observed_pairs:
            status = "dataset_observed_unverified"
            is_valid = None
            reason = (
                "This endpoint combination occurs in the "
                "original dataset but is outside the strict "
                "expected relationship pattern. Further "
                "schema interpretation is required."
            )

        else:
            status = "potential_label_mismatch"
            is_valid = False
            reason = (
                "This endpoint combination was not found "
                "in the observed original dataset schema."
            )

        return {
            "is_valid": is_valid,
            "validation_status": status,
            "reason": reason,
            "relationship_category": category,
            "source_labels": source_labels,
            "target_labels": target_labels,
        }
