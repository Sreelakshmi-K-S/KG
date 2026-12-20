
import json
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

CATALOGUE_FILE = BASE_DIR / "data" / "entity_catalogue.json"
VECTOR_FILE = (
    BASE_DIR / "data" / "mkg_gc_original" / "embedding_vectors.npz"
)

print("Loading entity catalogue...")

with CATALOGUE_FILE.open(encoding="utf-8") as f:
    catalogue = json.load(f)

print("Loading exported vectors...")

data = np.load(VECTOR_FILE, allow_pickle=False)

vector_ids = set(data["entity_ids"].tolist())
vectors = data["vectors"]

catalogue_ids = {
    entity["id"]
    for entity in catalogue
    if entity.get("id")
}

expected_ids = {
    entity["id"]
    for entity in catalogue
    if entity.get("has_embedding") is True
}

print("\n" + "=" * 55)
print("FINAL EMBEDDING VERIFICATION")
print("=" * 55)

print("Total catalogue entities:", len(catalogue_ids))
print("Catalogue entities marked with embeddings:", len(expected_ids))
print("Exported vector records:", len(vector_ids))
print("Vector dimensions:", vectors.shape[1])

print("\nVector validation:")
print("All values finite:", bool(np.isfinite(vectors).all()))
print("All IDs unique:", len(vector_ids) == len(data["entity_ids"]))

print("\nID comparison:")
print("Vectors missing from catalogue:", len(vector_ids - catalogue_ids))
print("Vectors not marked has_embedding:", len(vector_ids - expected_ids))
print("Catalogue embedding IDs without vectors:", len(expected_ids - vector_ids))

if (
    vector_ids == expected_ids
    and vectors.shape == (16746, 150)
    and np.isfinite(vectors).all()
):
    print("\nSUCCESS: Embeddings match the catalogue!")
else:
    print("\nCHECK REQUIRED: Some differences were detected.")
