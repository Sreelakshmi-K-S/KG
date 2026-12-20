
import json
import numpy as np
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

CATALOGUE_FILE = DATA_DIR / "entity_catalogue.json"
VECTOR_FILE = (
    DATA_DIR / "mkg_gc_original" / "embedding_vectors.npz"
)

BACKUP_FILE = DATA_DIR / "entity_catalogue_backup.json"

print("Loading entity catalogue...")

with CATALOGUE_FILE.open(encoding="utf-8") as f:
    catalogue = json.load(f)

print("Loading exported vectors...")

with np.load(VECTOR_FILE, allow_pickle=False) as data:
    vector_ids = set(data["entity_ids"].tolist())

# Make a backup before modifying anything
shutil.copy2(CATALOGUE_FILE, BACKUP_FILE)

updated_true = 0
updated_false = 0

for entity in catalogue:

    entity_id = entity.get("id")

    if entity_id in vector_ids:
        entity["has_embedding"] = True
        updated_true += 1
    else:
        entity["has_embedding"] = False
        updated_false += 1

# Save updated catalogue
with CATALOGUE_FILE.open("w", encoding="utf-8") as f:
    json.dump(catalogue, f, indent=2, ensure_ascii=False)

print("\n" + "=" * 50)
print("CATALOGUE EMBEDDING FLAG UPDATE")
print("=" * 50)

print("Total entities:", len(catalogue))
print("Marked with embeddings:", updated_true)
print("Marked without embeddings:", updated_false)
print("Backup:", BACKUP_FILE)

print("\nUpdate completed successfully!")
