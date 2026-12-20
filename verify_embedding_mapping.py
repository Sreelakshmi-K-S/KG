
import json
import pickle
from pathlib import Path

base = Path("data/mkg_gc_original")

with open(base / "ent2embeddings.pk", "rb") as f:
    embeddings = pickle.load(f)

with open(base / "entities.txt", encoding="utf-8") as f:
    original = {x.strip().casefold() for x in f if x.strip()}

with open("data/entity_catalogue.json", encoding="utf-8") as f:
    catalogue = json.load(f)

catalogue_names = {
    x["name"].strip().casefold()
    for x in catalogue if x.get("name")
}

embedding_names = {
    str(x).strip().casefold() for x in embeddings
}

print("ENTITY AND EMBEDDING MAPPING")
print("----------------------------")
print("Original entities:", len(original))
print("Catalogue entities:", len(catalogue_names))
print("Embedding records:", len(embedding_names))

print("\nEmbedding keys found in original entities:",
      len(embedding_names & original))

print("Embedding keys found in our catalogue:",
      len(embedding_names & catalogue_names))

print("Embedding keys missing from original entities:",
      len(embedding_names - original))

print("\nSample embedding keys:")
print(list(embeddings.keys())[:15])

print("\nSample unmatched embedding keys:")
print(list(embedding_names - original)[:15])
