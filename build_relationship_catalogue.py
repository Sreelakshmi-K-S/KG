
import csv
import json
from pathlib import Path
from collections import Counter

# Input and output locations
INPUT_FILE = Path(
    r"C:\Users\ctjin\Downloads"
    r"\neo4j_query_table_data_2026-12-14.csv"
)

OUTPUT_DIR = Path(__file__).resolve().parent / "data"
OUTPUT_FILE = OUTPUT_DIR / "relationship_catalogue.json"

EXPECTED_COLUMNS = [
    "source_id",
    "source_name",
    "source_type",
    "relationship_type",
    "relationship_properties",
    "target_id",
    "target_name",
    "target_type",
]


def unwrap_export_line(line):
    """
    The exported file wraps each CSV record inside another
    quoted field. Remove that outer layer.
    """
    line = line.rstrip("\r\n")

    if line.startswith('"') and line.endswith('"'):
        return line[1:-1].replace('""', '"')

    return line


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Relationship export not found: {INPUT_FILE}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    relationship_counts = Counter()
    total_records = 0
    invalid_records = 0
    invalid_properties = 0

    with INPUT_FILE.open(
        "r", encoding="utf-8-sig", newline=""
    ) as source, OUTPUT_FILE.open(
        "w", encoding="utf-8"
    ) as output:

        # First line is the export heading: data
        source.readline()

        # Second line contains the actual CSV column names
        header_line = source.readline()
        header = next(
            csv.reader([unwrap_export_line(header_line)])
        )

        if header != EXPECTED_COLUMNS:
            raise ValueError(
                "Unexpected relationship columns:\n"
                f"Found: {header}\n"
                f"Expected: {EXPECTED_COLUMNS}"
            )

        output.write("[\n")
        first_record = True

        for line_number, line in enumerate(source, start=3):
            if not line.strip():
                continue

            try:
                unwrapped = unwrap_export_line(line)
                values = next(csv.reader([unwrapped]))

                if len(values) != 8:
                    invalid_records += 1
                    print(
                        f"Skipping line {line_number}: "
                        f"expected 8 columns, got {len(values)}"
                    )
                    continue

                (
                    source_id,
                    source_name,
                    source_type,
                    relationship_type,
                    properties_text,
                    target_id,
                    target_name,
                    target_type,
                ) = values

                try:
                    properties = json.loads(properties_text)
                except json.JSONDecodeError:
                    properties = {
                        "raw_properties": properties_text
                    }
                    invalid_properties += 1

                relationship = {
                    "source_id": source_id,
                    "source_name": source_name,
                    "source_type": source_type,
                    "relationship_type": relationship_type,
                    "relationship_properties": properties,
                    "target_id": target_id,
                    "target_name": target_name,
                    "target_type": target_type,
                }

                if not first_record:
                    output.write(",\n")

                json.dump(
                    relationship,
                    output,
                    ensure_ascii=False
                )

                first_record = False
                total_records += 1
                relationship_counts[relationship_type] += 1

            except Exception as error:
                invalid_records += 1
                print(
                    f"Error at line {line_number}: {error}"
                )

        output.write("\n]\n")

    print("\nRELATIONSHIP CATALOGUE CREATED")
    print("=" * 55)
    print("Total valid relationships:", total_records)
    print("Invalid records:", invalid_records)
    print("Invalid relationship properties:", invalid_properties)

    print("\nRelationship type distribution:")
    for name, count in sorted(relationship_counts.items()):
        print(f"{name}: {count}")

    print("\nOutput file:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()
