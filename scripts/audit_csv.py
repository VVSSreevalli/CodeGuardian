import csv
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"

EXPECTED_COLUMNS = [
    "id", "language", "task", "code", "label", "issue_type",
    "severity", "explanation", "fixed_code", "fix_explanation", "source"
]

CSV_FILES = [
    "train.csv",
    "validation.csv",
    "test.csv",
    "codeguardian_dataset_v2.csv",
]

def audit_csv(filename):
    matches = list(DATASET_ROOT.rglob(filename))

    if not matches:
        print(f"\nERROR: {filename} not found.")
        return

    path = matches[0]
    print(f"\n{'=' * 65}")
    print(f"FILE: {filename}")
    print(f"Path: {path}")

    row_count = 0
    missing_counts = Counter()
    labels = Counter()
    languages = Counter()
    tasks = Counter()
    ids = Counter()
    malformed_rows = 0

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            columns = reader.fieldnames or []
            print(f"Columns: {len(columns)}")
            print(f"Schema matches expected: {columns == EXPECTED_COLUMNS}")

            missing_columns = set(EXPECTED_COLUMNS) - set(columns)
            extra_columns = set(columns) - set(EXPECTED_COLUMNS)

            if missing_columns:
                print(f"Missing columns: {sorted(missing_columns)}")
            if extra_columns:
                print(f"Extra columns: {sorted(extra_columns)}")

            for row in reader:
                row_count += 1

                if None in row or any(value is None for value in row.values()):
                    malformed_rows += 1

                for column in EXPECTED_COLUMNS:
                    value = row.get(column)
                    if value is None or not value.strip():
                        missing_counts[column] += 1

                labels[row.get("label", "").strip()] += 1
                languages[row.get("language", "").strip()] += 1
                tasks[row.get("task", "").strip()] += 1
                ids[row.get("id", "").strip()] += 1

    except (OSError, UnicodeError, csv.Error) as error:
        print(f"ERROR reading file: {error}")
        return

    duplicate_ids = sum(count - 1 for count in ids.values() if count > 1)

    print(f"Data rows: {row_count:,}")
    print(f"Malformed rows: {malformed_rows}")
    print(f"Rows with duplicate IDs: {duplicate_ids}")
    print(f"Missing/blank values by column: {dict(missing_counts)}")
    print(f"Label distribution: {dict(labels)}")
    print(f"Language count: {len(languages)}")
    print(f"Languages: {sorted(languages)}")
    print(f"Task distribution: {dict(tasks)}")

    if filename != "codeguardian_dataset_v2.csv":
        print("Split audit completed.")

for csv_filename in CSV_FILES:
    audit_csv(csv_filename)

print(f"\n{'=' * 65}")
print("CSV AUDIT FINISHED — NO FILES MODIFIED")
