
import csv
from pathlib import Path

base = Path(r"C:\Users\ctjin\Downloads")

files = {
    "NODES": base / "allnodes.csv",
    "RELATIONSHIPS": base / "allreltn.csv",
}

for title, path in files.items():
    print(f"\n{'=' * 60}")
    print(title)
    print(f"{'=' * 60}")

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        print("Columns:", reader.fieldnames)

        for i, row in enumerate(reader):
            if i == 0:
                for key, value in row.items():
                    print(f"\n{key}:")
                    print(str(value)[:2000])

            if i >= 2:
                break

        f.seek(0)
        count = sum(1 for _ in csv.DictReader(f))

        print("\nTotal records:", count)
