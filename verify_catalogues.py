
import json
from pathlib import Path
from collections import Counter

data_dir = Path(__file__).parent / "data"

files = [
    "entity_catalogue.json",
    "relationship_catalogue.json",
]

for filename in files:
    path = data_dir / filename

    print("\n" + "=" * 55)
    print(filename)

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    with path.open("r", encoding="utf-8") as f:
        records = json.load(f)

    print("Total records:", len(records))

    if filename == "entity_catalogue.json":
        counts = Counter(x["type"] for x in records)
        print("Entity distribution:", dict(counts))
        print("Sample entity:", records[0])

    else:
        counts = Counter(
            x["relationship_type"] for x in records
        )
        print("Relationship distribution:", dict(counts))
        print("Sample relationship:", records[0])

print("\nVerification completed.")
