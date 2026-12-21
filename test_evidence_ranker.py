
from retrieval.evidence_ranker import EvidenceRanker


def main():
    results = [
        {
            "source_name": "gastric carcinoma",
            "target_name": "MAPK",
            "target_labels": ["Entity", "Gene"],
            "hop_count": 1,
            "path_relationships": [
                {
                    "relationship_type": "GENE_ASSOCIATED_WITH_DISEASE",
                    "evidence_count": 8,
                    "validation": {
                        "validation_status": "consistent"
                    },
                }
            ],
        },
        {
            "source_name": "gastric carcinoma",
            "target_name": "TP53",
            "target_labels": ["Entity", "Gene"],
            "hop_count": 2,
            "path_relationships": [
                {
                    "relationship_type": "GENE_ASSOCIATED_WITH_GENE",
                    "evidence_count": 3,
                    "validation": {
                        "validation_status": "potential_label_mismatch"
                    },
                },
                {
                    "relationship_type": "GENE_ASSOCIATED_WITH_GENE",
                    "evidence_count": 5,
                    "validation": {
                        "validation_status": "consistent"
                    },
                },
            ],
        },
    ]

    ranker = EvidenceRanker()

    ranked = ranker.rank_results(
        results,
        target_entity_types=["Gene"],
    )

    print("\nEVIDENCE RANKING RESULTS")
    print("-" * 40)

    for result in ranked:
        print(
            f"Rank: {result['ranking']['rank']} | "
            f"Target: {result['target_name']} | "
            f"Score: {result['ranking']['total_score']}"
        )

        print("Score details:", result["ranking"])


if __name__ == "__main__":
    main()
