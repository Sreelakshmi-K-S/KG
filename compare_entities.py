
import json
from pathlib import Path

original_path = Path("data/mkg_gc_original/entities.txt")
catalogue_path = Path("data/entity_catalogue.json")

with original_path.open(encoding="utf-8") as f:
    original = {line.strip().casefold() for line in f if line.strip()}

with catalogue_path.open(encoding="utf-8") as f:
    catalogue_data = json.load(f)

catalogue = {
    item["name"].strip().casefold()
    for item in catalogue_data
    if item.get("name")
}

common = original & catalogue
only_original = original - catalogue
only_catalogue = catalogue - original

print("ORIGINAL ENTITIES:", len(original))
print("CATALOGUE ENTITIES:", len(catalogue))
print("COMMON ENTITIES:", len(common))
print("ONLY IN ORIGINAL:", len(only_original))
print("ONLY IN CATALOGUE:", len(only_catalogue))

print("\nExamples only in original:")
print(list(only_original)[:10])

print("\nExamples only in catalogue:")
print(list(only_catalogue)[:10])
