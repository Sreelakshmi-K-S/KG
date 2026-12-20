
import csv
from pathlib import Path

base = Path(r"C:\Users\ctjin\Downloads")

files = [
    "allnodes.csv",
    "nodes.csv.csv",
    "nodes1.csv",
    "nodes2.csv",
    "nodes3.csv",
    "nodes4.csv",
    "nodes5.csv",
    "allreltn.csv",
    "relationships.csv.csv",
]

print("\nKNOWLEDGE GRAPH EXPORT SUMMARY")
print("=" * 75)

for filename in files:
    path = base / filename

    if not path.exists():
        print(f"\n{filename}: NOT FOUND")
        continue

    with path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        count = sum(1 for _ in reader)

    print(f"\nFile: {filename}")
    print(f"Records: {count}")
    print(f"Columns: {headers}")
    print(f"Size: {path.stat().st_size:,} bytes")

print("\nInspection completed.")
