
import csv
from pathlib import Path

report_path = Path("data/neo4j_mapping_report.csv")

with report_path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

catalogue_names = {
    row["catalogue_name"].strip().casefold()
    for row in rows
    if row["status"] == "NOT_FOUND_IN_NEO4J"
}

neo4j_names = [
    row["neo4j_name"].strip().casefold()
    for row in rows
    if row["status"] == "NOT_FOUND_IN_CATALOGUE"
]

matched = []
unmatched = []

for neo4j_name in neo4j_names:
    candidates = [neo4j_name]

    if neo4j_name.startswith("{"):
        candidates.append(neo4j_name[1:])

    if neo4j_name.endswith("}"):
        candidates.append(neo4j_name[:-1])

    if neo4j_name.startswith("{") and neo4j_name.endswith("}"):
        candidates.append(neo4j_name[1:-1])

    valid_matches = [
        candidate for candidate in candidates
        if candidate in catalogue_names
    ]

    if len(set(valid_matches)) == 1:
        matched.append((neo4j_name, valid_matches[0]))
    else:
        unmatched.append(neo4j_name)

print("\nFINAL BRACE VERIFICATION")
print("-" * 40)
print("Verified matches:", len(matched))
print("Unmatched:", len(unmatched))

for original, catalogue in matched:
    if original != catalogue:
        print("\nNeo4j:", original)
        print("Catalogue:", catalogue)

for name in unmatched:
    print("\nMANUAL REVIEW:", name)
