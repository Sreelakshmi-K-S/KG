import json
from pathlib import Path
from collections import Counter
from neo4j import GraphDatabase

catalogue_path = Path("data/relationship_catalogue.json")

# Read relationship catalogue
with catalogue_path.open("r", encoding="utf-8") as f:
    catalogue = json.load(f)

if isinstance(catalogue, dict):
    records = list(catalogue.values())
else:
    records = catalogue

print("\nRELATIONSHIP CATALOGUE")
print("=" * 45)
print("Total records:", len(records))

print("\nFirst 3 catalogue records:")
for record in records[:3]:
    print(json.dumps(record, indent=2, ensure_ascii=False))

print("\nCatalogue field names:")
if records:
    print(list(records[0].keys()))

# Relationship type distribution
type_counts = Counter()

for record in records:
    relation_type = (
        record.get("type")
        or record.get("relationship_type")
        or record.get("relation")
        or "UNKNOWN"
    )
    type_counts[relation_type] += 1

print("\nCatalogue relationship distribution:")
for relation_type, count in type_counts.most_common():
    print(relation_type, ":", count)


# Connect to Neo4j
uri = input("\nEnter Neo4j URI: ").strip()
username = input("Enter Neo4j username: ").strip()
password = input("Enter Neo4j password: ").strip()

driver = GraphDatabase.driver(uri, auth=(username, password))

with driver.session(database="neo4j") as session:

    total = session.run("""
        MATCH ()-[r]->()
        RETURN count(r) AS total
    """).single()["total"]

    relationship_types = session.run("""
        MATCH ()-[r]->()
        RETURN type(r) AS relationship_type, count(r) AS total
        ORDER BY total DESC
    """).data()

    samples = session.run("""
        MATCH (a:Entity)-[r]->(b:Entity)
        RETURN a.name AS source,
               properties(r) AS properties,
               b.name AS target
        LIMIT 3
    """).data()

driver.close()

print("\nNEO4J RELATIONSHIP INFORMATION")
print("=" * 45)
print("Total relationships:", total)

print("\nNeo4j relationship types:")
for item in relationship_types:
    print(item)

print("\nSample Neo4j relationships:")
for item in samples:
    print(item)