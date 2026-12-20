
import json
import csv
import re
import unicodedata
from pathlib import Path
from collections import defaultdict

# --------------------------------------------------
# FILE PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

EMBEDDING_FILE = BASE_DIR / "data" / "mkg_gc_original" / "ent2embeddings.pk"
CATALOGUE_FILE = BASE_DIR / "data" / "entity_catalogue.json"
OUTPUT_FILE = BASE_DIR / "data" / "mkg_gc_original" / "embedding_mapping_review.csv"


# --------------------------------------------------
# NAME NORMALIZATION
# --------------------------------------------------

def exact_normalize(name):
    """Preserve Unicode distinctions during exact matching."""
    return unicodedata.normalize("NFC", str(name)).casefold().strip()


def formatting_normalize(name):
    """
    Normalize punctuation and spacing for candidate matching.
    This is only used when exact matching fails.
    """
    name = unicodedata.normalize("NFKC", str(name)).casefold()
    name = name.replace("β", "beta").replace("α", "alpha")
    name = re.sub(r"[^a-z0-9]+", "", name)
    return name


# --------------------------------------------------
# LOAD EMBEDDINGS
# --------------------------------------------------

print("Loading embedding dictionary...")

import pickle

with EMBEDDING_FILE.open("rb") as f:
    embeddings = pickle.load(f)

print("Embedding records:", len(embeddings))


# --------------------------------------------------
# LOAD ENTITY CATALOGUE
# --------------------------------------------------

print("Loading entity catalogue...")

with CATALOGUE_FILE.open(encoding="utf-8") as f:
    catalogue = json.load(f)

print("Catalogue entities:", len(catalogue))


# --------------------------------------------------
# BUILD SEARCH INDEXES
# --------------------------------------------------

exact_index = defaultdict(list)
normalized_index = defaultdict(list)

for entity in catalogue:
    name = entity.get("name", "")
    entity_id = entity.get("id", "")

    if not name or not entity_id:
        continue

    exact_index[exact_normalize(name)].append(entity)

    normalized_index[formatting_normalize(name)].append(entity)


# --------------------------------------------------
# MATCH EMBEDDING NAMES
# --------------------------------------------------

results = []

exact_matches = 0
normalized_matches = 0
ambiguous_matches = 0
unmatched_matches = 0

for embedding_name in embeddings:

    embedding_name = str(embedding_name)

    exact_key = exact_normalize(embedding_name)
    normalized_key = formatting_normalize(embedding_name)

    exact_candidates = exact_index.get(exact_key, [])

    # STEP 1: Exact matching
    if len(exact_candidates) == 1:

        entity = exact_candidates[0]

        results.append({
            "embedding_name": embedding_name,
            "status": "EXACT_MATCH",
            "entity_id": entity["id"],
            "entity_name": entity["name"],
            "entity_type": entity.get("type", ""),
            "candidate_ids": entity["id"],
            "candidate_names": entity["name"]
        })

        exact_matches += 1
        continue

    elif len(exact_candidates) > 1:

        results.append({
            "embedding_name": embedding_name,
            "status": "AMBIGUOUS_EXACT",
            "entity_id": "",
            "entity_name": "",
            "entity_type": "",
            "candidate_ids": "|".join(
                str(x["id"]) for x in exact_candidates
            ),
            "candidate_names": "|".join(
                str(x["name"]) for x in exact_candidates
            )
        })

        ambiguous_matches += 1
        continue

    # STEP 2: Formatting-normalized matching
    candidates = normalized_index.get(normalized_key, [])

    # Remove duplicate entries referring to the same ID
    unique_candidates = {
        entity["id"]: entity for entity in candidates
    }

    candidates = list(unique_candidates.values())

    if len(candidates) == 1:

        entity = candidates[0]

        results.append({
            "embedding_name": embedding_name,
            "status": "NORMALIZED_MATCH",
            "entity_id": entity["id"],
            "entity_name": entity["name"],
            "entity_type": entity.get("type", ""),
            "candidate_ids": entity["id"],
            "candidate_names": entity["name"]
        })

        normalized_matches += 1

    elif len(candidates) > 1:

        results.append({
            "embedding_name": embedding_name,
            "status": "AMBIGUOUS_NORMALIZED",
            "entity_id": "",
            "entity_name": "",
            "entity_type": "",
            "candidate_ids": "|".join(
                str(x["id"]) for x in candidates
            ),
            "candidate_names": "|".join(
                str(x["name"]) for x in candidates
            )
        })

        ambiguous_matches += 1

    else:

        results.append({
            "embedding_name": embedding_name,
            "status": "UNMATCHED",
            "entity_id": "",
            "entity_name": "",
            "entity_type": "",
            "candidate_ids": "",
            "candidate_names": ""
        })

        unmatched_matches += 1


# --------------------------------------------------
# SAVE REVIEW REPORT
# --------------------------------------------------

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

fieldnames = [
    "embedding_name",
    "status",
    "entity_id",
    "entity_name",
    "entity_type",
    "candidate_ids",
    "candidate_names"
]

with OUTPUT_FILE.open("w", newline="", encoding="utf-8-sig") as f:

    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(results)


# --------------------------------------------------
# DISPLAY SUMMARY
# --------------------------------------------------

print("\n" + "=" * 55)
print("EMBEDDING TO ENTITY MAPPING REPORT")
print("=" * 55)

print("Total embeddings:", len(embeddings))
print("Exact matches:", exact_matches)
print("Normalized matches:", normalized_matches)
print("Ambiguous matches:", ambiguous_matches)
print("Unmatched:", unmatched_matches)

print("\nTotal safely matched:", exact_matches + normalized_matches)

print("\nReview file saved at:")
print(OUTPUT_FILE)

print("\nFirst 10 ambiguous examples:")

count = 0

for item in results:
    if item["status"].startswith("AMBIGUOUS"):
        print("\nEmbedding:", item["embedding_name"])
        print("Candidates:", item["candidate_names"])

        count += 1

        if count == 10:
            break

print("\nMapping analysis completed.")
