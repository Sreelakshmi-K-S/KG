
import csv
import json
from pathlib import Path
from collections import Counter

from neo4j import GraphDatabase


# --------------------------------------------------
# FILE PATHS
# --------------------------------------------------

catalogue_path = Path("data/relationship_catalogue.json")
entity_mapping_path = Path("data/final_entity_mapping.csv")

report_path = Path("data/relationship_verification_report.csv")


# --------------------------------------------------
# NORMALIZATION
# --------------------------------------------------

def normalize(name):
    return " ".join(str(name).strip().casefold().split())


# --------------------------------------------------
# LOAD RELATIONSHIP CATALOGUE
# --------------------------------------------------

with catalogue_path.open("r", encoding="utf-8") as f:
    catalogue = json.load(f)

if isinstance(catalogue, dict):
    catalogue = list(catalogue.values())

print("\nRELATIONSHIP VERIFICATION")
print("=" * 55)

print("Catalogue relationships:", len(catalogue))


# --------------------------------------------------
# LOAD VERIFIED ENTITY MAPPING
# --------------------------------------------------

neo4j_to_catalogue = {}

with entity_mapping_path.open(
    "r", encoding="utf-8-sig", newline=""
) as f:

    reader = csv.DictReader(f)

    for row in reader:
        neo4j_name = normalize(row["neo4j_name"])
        catalogue_id = row["catalogue_id"]

        neo4j_to_catalogue[neo4j_name] = catalogue_id

print("Verified entity mappings:", len(neo4j_to_catalogue))


# --------------------------------------------------
# CREATE CATALOGUE RELATIONSHIP SIGNATURES
# --------------------------------------------------

catalogue_relationships = Counter()
catalogue_invalid = 0

for record in catalogue:

    source_id = record.get("source_id")
    target_id = record.get("target_id")

    properties = record.get("relationship_properties") or {}

    raw_relation = properties.get("raw_relation", "")

    if not source_id or not target_id or not raw_relation:
        catalogue_invalid += 1
        continue

    signature = (
        source_id,
        target_id,
        normalize(raw_relation)
    )

    catalogue_relationships[signature] += 1


# --------------------------------------------------
# CONNECT TO NEO4J
# --------------------------------------------------

uri = input("\nEnter Neo4j URI: ").strip()
username = input("Enter Neo4j username: ").strip()
password = input("Enter Neo4j password: ").strip()

driver = GraphDatabase.driver(
    uri,
    auth=(username, password)
)

neo4j_relationships = Counter()

unmapped_endpoints = []
missing_relation_type = []
neo4j_total = 0

try:

    with driver.session(database="neo4j") as session:

        result = session.run("""
            MATCH (source:Entity)-[r]->(target:Entity)
            RETURN source.name AS source_name,
                   target.name AS target_name,
                   r.type AS raw_relation
        """)

        for record in result:

            neo4j_total += 1

            source_name = normalize(record["source_name"])
            target_name = normalize(record["target_name"])
            raw_relation = record["raw_relation"]

            source_id = neo4j_to_catalogue.get(source_name)
            target_id = neo4j_to_catalogue.get(target_name)

            if not source_id or not target_id:

                unmapped_endpoints.append({
                    "source": source_name,
                    "target": target_name
                })
                continue

            if not raw_relation:

                missing_relation_type.append({
                    "source": source_name,
                    "target": target_name
                })
                continue

            signature = (
                source_id,
                target_id,
                normalize(raw_relation)
            )

            neo4j_relationships[signature] += 1

finally:
    driver.close()


# --------------------------------------------------
# COMPARE RELATIONSHIP MULTISETS
# --------------------------------------------------

missing = catalogue_relationships - neo4j_relationships
extra = neo4j_relationships - catalogue_relationships

matched = sum(
    (catalogue_relationships & neo4j_relationships).values()
)


# --------------------------------------------------
# SAVE DIFFERENCE REPORT
# --------------------------------------------------

with report_path.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    fieldnames = [
        "status",
        "source_catalogue_id",
        "target_catalogue_id",
        "raw_relation",
        "count"
    ]

    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()

    for signature, count in missing.items():

        writer.writerow({
            "status": "MISSING_IN_NEO4J",
            "source_catalogue_id": signature[0],
            "target_catalogue_id": signature[1],
            "raw_relation": signature[2],
            "count": count
        })

    for signature, count in extra.items():

        writer.writerow({
            "status": "EXTRA_IN_NEO4J",
            "source_catalogue_id": signature[0],
            "target_catalogue_id": signature[1],
            "raw_relation": signature[2],
            "count": count
        })


# --------------------------------------------------
# FINAL REPORT
# --------------------------------------------------

print("\nFINAL RELATIONSHIP VERIFICATION")
print("=" * 55)

print("Catalogue relationships:", len(catalogue))
print("Neo4j relationships checked:", neo4j_total)

print("Valid catalogue signatures:", sum(catalogue_relationships.values()))
print("Valid Neo4j signatures:", sum(neo4j_relationships.values()))

print("Matched relationships:", matched)
print("Missing in Neo4j:", sum(missing.values()))
print("Extra in Neo4j:", sum(extra.values()))

print("Unmapped endpoints:", len(unmapped_endpoints))
print("Missing relationship types:", len(missing_relation_type))
print("Invalid catalogue records:", catalogue_invalid)

if (
    len(catalogue) == 107171
    and neo4j_total == 107171
    and not missing
    and not extra
    and not unmapped_endpoints
    and not missing_relation_type
    and catalogue_invalid == 0
):

    print("\nSUCCESS: RELATIONSHIP MAPPING VERIFIED.")

else:

    print("\nREVIEW REQUIRED: DIFFERENCES DETECTED.")

print("\nDifference report saved to:", report_path)
