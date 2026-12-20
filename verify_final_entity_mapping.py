import csv
import json
from pathlib import Path
from neo4j import GraphDatabase

# File paths
catalogue_path = Path("data/entity_catalogue.json")
output_path = Path("data/final_entity_mapping.csv")

# Load catalogue
with catalogue_path.open("r", encoding="utf-8") as f:
    catalogue = json.load(f)

if isinstance(catalogue, dict):
    catalogue = list(catalogue.values())


def normalize(name):
    return " ".join(name.strip().casefold().split())


# Create catalogue lookup
catalogue_lookup = {}

for entity in catalogue:
    name = entity.get("name", "")
    entity_id = entity.get("id", "")

    if name and entity_id:
        catalogue_lookup.setdefault(normalize(name), []).append(entity)


# Connect to Neo4j
uri = input("Enter Neo4j URI: ").strip()
username = input("Enter Neo4j username: ").strip()
password = input("Enter Neo4j password: ").strip()

driver = GraphDatabase.driver(uri, auth=(username, password))

with driver.session(database="neo4j") as session:
    result = session.run("""
        MATCH (n:Entity)
        WHERE n.name IS NOT NULL
        RETURN n.name AS name
    """)
    neo4j_names = [record["name"] for record in result]

driver.close()


# Verify mappings
mappings = []
unmatched = []
ambiguous = []

for neo4j_name in neo4j_names:

    candidates = [neo4j_name]

    if neo4j_name.startswith("{"):
        candidates.append(neo4j_name[1:])

    if neo4j_name.endswith("}"):
        candidates.append(neo4j_name[:-1])

    if neo4j_name.startswith("{") and neo4j_name.endswith("}"):
        candidates.append(neo4j_name[1:-1])

    matches = {}

    for candidate in candidates:
        for entity in catalogue_lookup.get(normalize(candidate), []):
            matches[entity["id"]] = entity

    if len(matches) == 1:
        entity = list(matches.values())[0]

        mappings.append({
            "neo4j_name": neo4j_name,
            "catalogue_name": entity["name"],
            "catalogue_id": entity["id"]
        })

    elif len(matches) == 0:
        unmatched.append(neo4j_name)

    else:
        ambiguous.append(neo4j_name)


# Check duplicate catalogue IDs
mapped_ids = [item["catalogue_id"] for item in mappings]
duplicate_ids = len(mapped_ids) - len(set(mapped_ids))


# Save report
with output_path.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["neo4j_name", "catalogue_name", "catalogue_id"]
    )
    writer.writeheader()
    writer.writerows(mappings)


print("\nFINAL ENTITY MAPPING VERIFICATION")
print("=" * 45)
print("Neo4j entities:", len(neo4j_names))
print("Catalogue entities:", len(catalogue))
print("Successfully mapped:", len(mappings))
print("Unmatched:", len(unmatched))
print("Ambiguous:", len(ambiguous))
print("Duplicate mappings:", duplicate_ids)

if (
    len(neo4j_names) == 24718
    and len(catalogue) == 24718
    and len(mappings) == 24718
    and not unmatched
    and not ambiguous
    and duplicate_ids == 0
):
    print("\nSUCCESS: ONE-TO-ONE MAPPING VERIFIED")
else:
    print("\nWARNING: FURTHER REVIEW REQUIRED")

print("\nReport saved:", output_path)