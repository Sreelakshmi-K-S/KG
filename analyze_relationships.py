
import csv
from collections import Counter

nodes = {}

# Read nodes
with open(
    "data/neo4j_import/nodes.csv",
    encoding="utf-8-sig",
    newline=""
) as file:
    reader = csv.DictReader(file)

    for row in reader:
        entity_id = row["entity_id:ID(Entity)"]
        label = row["primary_label"]
        nodes[entity_id] = label

print("TOTAL NODES:", len(nodes))

# Read relationships
counts = Counter()
missing = 0
total = 0

with open(
    "data/neo4j_import/relationships.csv",
    encoding="utf-8-sig",
    newline=""
) as file:
    reader = csv.DictReader(file)

    for row in reader:
        total += 1

        source_id = row[":START_ID(Entity)"]
        target_id = row[":END_ID(Entity)"]
        relationship = row[":TYPE"]

        source_label = nodes.get(source_id)
        target_label = nodes.get(target_id)

        if source_label is None or target_label is None:
            missing += 1

        counts[
            (relationship, source_label, target_label)
        ] += 1

print("\nTOTAL RELATIONSHIPS:", total)
print("UNMATCHED ENDPOINTS:", missing)

print("\nRELATIONSHIP CATEGORY AND ENDPOINT LABEL DISTRIBUTION")

for key, count in sorted(counts.items()):
    print(key, ":", count)
