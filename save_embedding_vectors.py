
import csv
import pickle
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ORIGINAL_DIR = DATA_DIR / "mkg_gc_original"

PICKLE_FILE = ORIGINAL_DIR / "ent2embeddings.pk"
MAPPING_FILE = ORIGINAL_DIR / "embedding_mapping_review.csv"

OUTPUT_FILE = ORIGINAL_DIR / "embedding_vectors.npz"

print("Loading original embedding dictionary...")

with PICKLE_FILE.open("rb") as f:
    embeddings = pickle.load(f)

print("Loading verified mapping report...")

with MAPPING_FILE.open(encoding="utf-8-sig", newline="") as f:
    mappings = list(csv.DictReader(f))

vectors = []
entity_ids = []
entity_names = []

for item in mappings:

    status = item["status"]

    if status not in ("EXACT_MATCH", "NORMALIZED_MATCH"):
        continue

    embedding_name = item["embedding_name"]
    entity_id = item["entity_id"]
    entity_name = item["entity_name"]

    if not entity_id:
        continue

    if embedding_name not in embeddings:
        raise ValueError(
            f"Embedding not found: {embedding_name}"
        )

    vector = np.asarray(
        embeddings[embedding_name],
        dtype=np.float32
    ).reshape(-1)

    if vector.shape != (150,):
        raise ValueError(
            f"Unexpected vector shape for {embedding_name}: "
            f"{vector.shape}"
        )

    vectors.append(vector)
    entity_ids.append(entity_id)
    entity_names.append(entity_name)


# Convert to NumPy arrays
vectors = np.stack(vectors).astype(np.float32)
entity_ids = np.asarray(entity_ids, dtype=str)
entity_names = np.asarray(entity_names, dtype=str)


# Validate mapping
if len(set(entity_ids.tolist())) != len(entity_ids):
    raise ValueError("Duplicate entity IDs detected!")

if len(vectors) != 16746:
    raise ValueError(
        f"Expected 16746 vectors, found {len(vectors)}"
    )


# Save using safe NumPy format
np.savez_compressed(
    OUTPUT_FILE,
    entity_ids=entity_ids,
    entity_names=entity_names,
    vectors=vectors
)

print("\n" + "=" * 50)
print("EMBEDDING VECTOR EXPORT REPORT")
print("=" * 50)

print("Total vectors:", len(vectors))
print("Vector dimensions:", vectors.shape[1])
print("Data type:", vectors.dtype)
print("Unique entity IDs:", len(set(entity_ids.tolist())))
print("Output file:", OUTPUT_FILE)

print("\nEmbedding export completed successfully!")
