
import csv
import json
import re
from pathlib import Path
from collections import Counter

PROJECT_DIR = Path(__file__).resolve().parent
DOWNLOADS_DIR = Path.home() / "Downloads"
OUTPUT_DIR = PROJECT_DIR / "data"
OUTPUT_FILE = OUTPUT_DIR / "entity_catalogue.json"

NODE_FILES = [
    DOWNLOADS_DIR / f"nodes{i}.csv"
    for i in range(1, 6)
]


def parse_properties(raw):
    result = {}

    if not raw:
        return result

    keys = ["has_embedding", "primary_label", "name", "text_description"]

    pattern = (
        r"(?:^|,\s*)("
        + "|".join(keys)
        + r")\s*:\s*"
    )

    matches = list(re.finditer(pattern, raw))

    for i, match in enumerate(matches):
        key = match.group(1)
        start = match.end()

        end = (
            matches[i + 1].start()
            if i + 1 < len(matches)
            else len(raw)
        )

        value = raw[start:end].strip().strip("{}").strip()

        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]

        if key == "has_embedding":
            value = value.upper() == "TRUE"

        result[key] = value

    return result


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    entities = []
    seen_ids = set()

    for path in NODE_FILES:
        print(f"\nReading {path.name}...")

        if not path.exists():
            print("WARNING: File not found:", path)
            continue

        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            for row in reader:
                node_id = (row.get("node_id") or "").strip()

                if not node_id or node_id in seen_ids:
                    continue

                properties = parse_properties(row.get("properties", ""))

                name = properties.get("name", "")
                entity_type = properties.get("primary_label", "")

                if not name or not entity_type:
                    continue

                entities.append({
                    "id": node_id,
                    "name": name,
                    "type": entity_type,
                    "synonyms": [],
                    "description": properties.get("text_description", ""),
                    "has_embedding": properties.get("has_embedding", False),
                    "source": "Neo4j PubMed knowledge graph"
                })

                seen_ids.add(node_id)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(entities, file, indent=2, ensure_ascii=False)

    print("\nENTITY CATALOGUE CREATED")
    print("Total entities:", len(entities))
    print("Entity distribution:", dict(Counter(e["type"] for e in entities)))
    print("Saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
