
import json
import pickle
import re
from pathlib import Path
from collections import defaultdict

base = Path("data/mkg_gc_original")

with open(base / "ent2embeddings.pk", "rb") as f:
    embeddings = pickle.load(f)

with open("data/entity_catalogue.json", encoding="utf-8") as f:
    catalogue = json.load(f)

def normalize(name):
    name = name.casefold().strip()
    return re.sub(r"[^a-z0-9]+", "", name)

catalogue_index = defaultdict(list)

for entity in catalogue:
    catalogue_index[normalize(entity["name"])].append(entity)

matched = 0
unmatched = []
ambiguous = []

for embedding_name in embeddings:
    candidates = catalogue_index.get(normalize(str(embedding_name)), [])

    if len(candidates) == 1:
        matched += 1
    elif len(candidates) == 0:
        unmatched.append(embedding_name)
    else:
        ambiguous.append((embedding_name, candidates))

print("EMBEDDING NAME RESOLUTION")
print("-------------------------")
print("Total embeddings:", len(embeddings))
print("Uniquely matched:", matched)
print("Unmatched:", len(unmatched))
print("Ambiguous:", len(ambiguous))

print("\nUnmatched names:")
for name in unmatched:
    print(name)

print("\nAmbiguous names:")
for name, candidates in ambiguous:
    print(name, "->", [x["name"] for x in candidates])
