
import csv
from pathlib import Path
from collections import Counter

DATA_DIR = Path("data/neo4j_import")

NODES_FILE = DATA_DIR / "nodes.csv"
RELATIONSHIPS_FILE = DATA_DIR / "relationships.csv"

OUTPUT_FILE = DATA_DIR / "relationship_validation_report.csv"
SUMMARY_FILE = DATA_DIR / "relationship_validation_summary.csv"

# Expected endpoint labels.
# Both directions are accepted.
EXPECTED_LABELS = {
    "GENE_ASSOCIATED_WITH_GENE": {("Gene", "Gene")},
    "GENE_ASSOCIATED_WITH_DISEASE": {
        ("Gene", "Disease")
    },
    "DRUG_ASSOCIATED_WITH_GENE": {
    ("Drug", "Gene"),
    ("Drug", "Target"),
},
    "DRUG_ASSOCIATED_WITH_DRUG": {("Drug", "Drug")},
    "TREATS": {("Drug", "Disease")},
}


def read_nodes():
    node_labels = {}

    with NODES_FILE.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        for row in csv.DictReader(file):
            node_id = row["entity_id:ID(Entity)"]
            node_labels[node_id] = {
                "name": row["name"],
                "label": row["primary_label"],
            }

    return node_labels


def main():
    node_labels = read_nodes()

    total = 0
    matching = Counter()
    mismatching = Counter()
    suspicious_records = []

    with RELATIONSHIPS_FILE.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:
            total += 1

            start_id = row[":START_ID(Entity)"]
            end_id = row[":END_ID(Entity)"]
            relation = row[":TYPE"]

            start = node_labels.get(start_id)
            end = node_labels.get(end_id)

            if start is None or end is None:
                continue

            expected = EXPECTED_LABELS.get(relation)

            if expected is None:
                continue

            labels = (
                start["label"],
                end["label"],
            )

            reverse_labels = (
                end["label"],
                start["label"],
            )

            if (
                labels in expected
                or reverse_labels in expected
            ):
                matching[relation] += 1
            else:
                mismatching[relation] += 1

                suspicious_records.append({
                    "start_name": start["name"],
                    "start_label": start["label"],
                    "relationship": relation,
                    "end_name": end["name"],
                    "end_label": end["label"],
                    "evidence_count": row.get(
                        "evidence_count:long", ""
                    ),
                    "raw_relation": row.get(
                        "raw_relation", ""
                    ),
                    "splits": row.get("splits", ""),
                })

    # Export suspicious records.
    fields = [
        "start_name",
        "start_label",
        "relationship",
        "end_name",
        "end_label",
        "evidence_count",
        "raw_relation",
        "splits",
    ]

    with OUTPUT_FILE.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(suspicious_records)

    # Export category summary.
    with SUMMARY_FILE.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.writer(file)
        writer.writerow([
            "relationship",
            "matching",
            "mismatching",
            "total_checked",
        ])

        for relation in EXPECTED_LABELS:
            good = matching[relation]
            bad = mismatching[relation]

            writer.writerow([
                relation,
                good,
                bad,
                good + bad,
            ])

    print("\nRELATIONSHIP VALIDATION COMPLETED")
    print("----------------------------------")
    print("Total relationship records:", total)

    for relation in EXPECTED_LABELS:
        good = matching[relation]
        bad = mismatching[relation]

        print(f"\n{relation}")
        print("Matching:", good)
        print("Mismatching:", bad)

    print("\nSuspicious records:", len(suspicious_records))
    print("Detailed report:", OUTPUT_FILE)
    print("Summary report:", SUMMARY_FILE)


if __name__ == "__main__":
    main()
