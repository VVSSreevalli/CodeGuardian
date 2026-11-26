
import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"

SPLITS = ["train", "validation", "test"]

def find_file(filename):
    matches = list(DATASET_ROOT.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Cannot find {filename}")
    if len(matches) > 1:
        raise RuntimeError(f"Multiple copies found for {filename}: {matches}")
    return matches[0]

def read_csv_records(path):
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

def read_jsonl_records(path):
    records = []

    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                raise ValueError(
                    f"Blank JSONL line at {path.name}:{line_number}"
                )

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON at {path.name}:{line_number}: {error}"
                ) from error

            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected a JSON object at {path.name}:{line_number}"
                )

            records.append(record)

    return records

def normalize(record):
    # CSV values are strings; convert JSON values to comparable strings.
    return {
        key: "" if value is None else str(value)
        for key, value in record.items()
    }

def audit_split(split):
    csv_path = find_file(f"{split}.csv")
    jsonl_path = find_file(f"{split}.jsonl")

    csv_records = read_csv_records(csv_path)
    jsonl_records = read_jsonl_records(jsonl_path)

    print(f"\n{'=' * 60}")
    print(f"Split: {split}")
    print(f"CSV records:   {len(csv_records)}")
    print(f"JSONL records: {len(jsonl_records)}")

    if len(csv_records) != len(jsonl_records):
        print("[FAIL] Row counts differ.")
        return False

    mismatches = []

    for index, (csv_row, json_row) in enumerate(
        zip(csv_records, jsonl_records), start=1
    ):
        if normalize(csv_row) != normalize(json_row):
            mismatches.append(index)
            if len(mismatches) <= 3:
                print(f"[MISMATCH] Record {index}")
                csv_data = normalize(csv_row)
                json_data = normalize(json_row)

                for key in sorted(set(csv_data) | set(json_data)):
                    if csv_data.get(key) != json_data.get(key):
                        print(f"  {key}: CSV={csv_data.get(key)!r}")
                        print(f"       JSONL={json_data.get(key)!r}")

    if mismatches:
        print(f"[FAIL] Mismatched records: {len(mismatches)}")
        return False

    print("[PASS] All records match field by field.")
    return True

def main():
    results = []

    for split in SPLITS:
        try:
            results.append(audit_split(split))
        except (OSError, ValueError, RuntimeError) as error:
            print(f"\n[ERROR] {split}: {error}")
            results.append(False)

    print(f"\n{'=' * 60}")
    print(f"Splits passed: {sum(results)}/{len(results)}")

    if all(results):
        print("SUCCESS: CSV and JSONL records match.")
    else:
        print("AUDIT INCOMPLETE: Investigate failed splits.")

    print("No dataset files were modified.")

if __name__ == "__main__":
    main()
