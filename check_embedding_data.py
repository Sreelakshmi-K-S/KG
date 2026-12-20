
import pickle
import numpy as np
from pathlib import Path

path = Path("data/mkg_gc_original/ent2embeddings.pk")

print("Loading embedding dictionary...")

with path.open("rb") as f:
    embeddings = pickle.load(f)

print("\nEMBEDDING SUMMARY")
print("-----------------")
print("Object type:", type(embeddings))
print("Number of records:", len(embeddings))

if isinstance(embeddings, dict):
    first_key = next(iter(embeddings))
    first_value = embeddings[first_key]

    print("First key:", first_key)
    print("First value type:", type(first_value))

    if isinstance(first_value, np.ndarray):
        print("Vector shape:", first_value.shape)
        print("Vector dtype:", first_value.dtype)
        print("First 10 values:", first_value[:10])

print("\nEntity list count:",
      sum(1 for _ in open(
          "data/mkg_gc_original/entities.txt",
          encoding="utf-8"
      )))
