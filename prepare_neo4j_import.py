
import json
import csv
from pathlib import Path

# --------------------------------------------------
# PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = DATA_DIR / "neo4j_import"

ENTITY_FILE = DATA_DIR / "entity_catalogue.json"
RELATIONSHIP_FILE = DATA_DIR / "relationship_catalogue.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# LOAD CATALOGUES
# --------------------------------------------------

print("Loading entity catalogue...")

with ENTITY_FILE.open(encoding="utf-8") as f:
    entities = json.load(f)

print("Loading relationship catalogue...")

with RELATIONSHIP_FILE.open(encoding="utf-8") as f:
    relationships = json.load(f)

# --------------------------------------------------
# PREPARE NODE CSV
# --------------------------------------------------

nodes_file = OUTPUT_DIR / "nodes.csv"

print("Preparing nodes.csv...")

with nodes_file.open("w", newline="", encoding="utf-8-sig") as f:

    writer = csv.writer(f)

    writer.writerow([
        "entity_id:ID(Entity)",
        "name",
        "primary_label",
        "text_description",
        "has_embedding:boolean"
    ])

    for entity in entities:

        writer.writerow([
            entity["id"],
            entity["name"],
            entity.get("type", "Entity"),
            entity.get("description", ""),
            str(entity.get("has_embedding", False)).lower()
        ])

# --------------------------------------------------
# PREPARE RELATIONSHIP CSV
# --------------------------------------------------

relationships_file = OUTPUT_DIR / "relationships.csv"

print("Preparing relationships.csv...")

with relationships_file.open(
    "w", newline="", encoding="utf-8-sig"
) as f:

    writer = csv.writer(f)

    writer.writerow([
        ":START_ID(Entity)",
        ":END_ID(Entity)",
        ":TYPE",
        "evidence_count:long",
        "splits",
        "raw_relation"
    ])

    for relationship in relationships:

        properties = relationship.get(
            "relationship_properties", {}
        )

        writer.writerow([
            relationship["source_id"],
            relationship["target_id"],
            relationship["relationship_type"],
            properties.get("evidence_count", 0),
            properties.get("splits", ""),
            properties.get("raw_relation", "")
        ])

# --------------------------------------------------
# REPORT
# --------------------------------------------------

print("\n" + "=" * 50)
print("NEO4J IMPORT FILE PREPARATION REPORT")
print("=" * 50)

print("Total nodes:", len(entities))
print("Total relationships:", len(relationships))

print("\nGenerated files:")
print(nodes_file)
print(relationships_file)

print("\nPreparation completed!")
