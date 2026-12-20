
import json
import csv
import unicodedata
from pathlib import Path
from collections import Counter
from getpass import getpass

from neo4j import GraphDatabase

# --------------------------------------------------
# FILE PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

CATALOGUE_PATH = BASE_DIR / "data" / "entity_catalogue.json"
REPORT_PATH = BASE_DIR / "data" / "neo4j_mapping_report.csv"


# --------------------------------------------------
# NAME NORMALIZATION
# --------------------------------------------------

def normalize_name(name):
    if not isinstance(name, str):
        return ""

    name = unicodedata.normalize("NFC", name)
    return " ".join(name.casefold().split())


# --------------------------------------------------
# LOAD ENTITY CATALOGUE
# --------------------------------------------------

print("Loading entity catalogue...")

with CATALOGUE_PATH.open("r", encoding="utf-8") as file:
    catalogue = json.load(file)

catalogue_names = [
    entity["name"]
    for entity in catalogue
    if entity.get("name")
]

print("Catalogue entities:", len(catalogue_names))


# --------------------------------------------------
# CONNECT TO LOCAL NEO4J
# --------------------------------------------------

print("\nEnter the connection details for GastricCancerKG.")

uri = input(
    "Neo4j URI [neo4j://127.0.0.1:7687]: "
).strip() or "neo4j://127.0.0.1:7687"

username = input("Username [neo4j]: ").strip() or "neo4j"
password = getpass("Neo4j password: ")

driver = GraphDatabase.driver(
    uri,
    auth=(username, password)
)

try:
    driver.verify_connectivity()

    print("\nConnected successfully!")

    with driver.session(database="neo4j") as session:
        result = session.run("""
            MATCH (n:Entity)
            WHERE n.name IS NOT NULL
            RETURN n.name AS name
        """)

        neo4j_names = [record["name"] for record in result]

finally:
    driver.close()


# --------------------------------------------------
# COMPARE NAMES
# --------------------------------------------------

print("\nComparing entity names...")

catalogue_set = set(catalogue_names)
neo4j_set = set(neo4j_names)

catalogue_normalized = {
    normalize_name(name): name
    for name in catalogue_names
}

neo4j_normalized = {
    normalize_name(name): name
    for name in neo4j_names
}

exact_matches = catalogue_set & neo4j_set

catalogue_only = catalogue_set - neo4j_set
neo4j_only = neo4j_set - catalogue_set

normalized_matches = []
unmatched_catalogue = []

for name in catalogue_only:
    normalized = normalize_name(name)

    if normalized in neo4j_normalized:
        normalized_matches.append(
            (name, neo4j_normalized[normalized])
        )
    else:
        unmatched_catalogue.append(name)


# --------------------------------------------------
# SAVE MISMATCH REPORT
# --------------------------------------------------

with REPORT_PATH.open(
    "w",
    newline="",
    encoding="utf-8-sig"
) as file:

    writer = csv.writer(file)

    writer.writerow([
        "status",
        "catalogue_name",
        "neo4j_name"
    ])

    for name in unmatched_catalogue:
        writer.writerow([
            "NOT_FOUND_IN_NEO4J",
            name,
            ""
        ])

    for catalogue_name, neo4j_name in normalized_matches:
        writer.writerow([
            "NORMALIZED_MATCH",
            catalogue_name,
            neo4j_name
        ])

    for name in neo4j_only:
        writer.writerow([
            "NOT_FOUND_IN_CATALOGUE",
            "",
            name
        ])


# --------------------------------------------------
# FINAL REPORT
# --------------------------------------------------

print("\n" + "=" * 55)
print("NEO4J ENTITY MAPPING VERIFICATION")
print("=" * 55)

print("Catalogue entities:", len(catalogue_names))
print("Neo4j entities:", len(neo4j_names))

print("Exact matches:", len(exact_matches))
print("Normalized matches:", len(normalized_matches))
print("Unmatched catalogue entities:", len(unmatched_catalogue))
print("Neo4j-only entities:", len(neo4j_only))

print("\nTotal catalogue entities matched:",
      len(exact_matches) + len(normalized_matches))

if (
    len(catalogue_names) == len(neo4j_names)
    and not unmatched_catalogue
    and not neo4j_only
):
    print("\nSUCCESS: All catalogue entities match Neo4j!")
else:
    print("\nCHECK REQUIRED: Differences detected.")

print("\nMismatch report:", REPORT_PATH)
print("=" * 55)
