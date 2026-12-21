
import csv
from collections import Counter

nodes = {}

with open(
    "data/neo4j_import/nodes.csv",
    encoding="utf-8-sig",
    newline=""
) as file:
    reader = csv.DictReader(file)

    for row in reader:
        nodes[row["entity_id:ID(Entity)"]] = row["primary_label"]

counts = Counter()

with open(
    "data/neo4j_import/relationships.csv",
    encoding="utf-8-sig",
    newline=""
) as file:
    reader = csv.DictReader(file)

    for row in reader:
        source_label = nodes.get(row[":START_ID(Entity)"])
        target_label = nodes.get(row[":END_ID(Entity)"])

        normalized_type = row[":TYPE"]
        raw_relation = row["raw_relation"]

        counts[
            (
                normalized_type,
                raw_relation,
                source_label,
                target_label
            )
        ] += 1

print("\nRAW RELATIONSHIP AND ENDPOINT ANALYSIS")
print("=" * 90)

for key, count in sorted(counts.items()):
    print(
        f"Category: {key[0]} | "
        f"Raw: {key[1]} | "
        f"Source: {key[2]} | "
        f"Target: {key[3]} | "
        f"Count: {count}"
    )

print("\nTOTAL COMBINATIONS:", len(counts))
