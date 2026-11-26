
import csv
import hashlib
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"

SPLITS = ["train", "validation", "test"]

def find_file(filename):
    matches = list(DATASET_ROOT.rglob(filename))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {filename}; found {len(matches)}"
        )
    return matches[0]

def read_csv(filename):
    with find_file(filename).open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        return list(csv.DictReader(file))

def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def main():
    id_locations = defaultdict(list)
    code_locations = defaultdict(list)
    id_conflicts = []
    code_label_conflicts = []

    split_records = {}

    for split in SPLITS:
        records = read_csv(f"{split}.csv")
        split_records[split] = records

        for row_number, row in enumerate(records, start=2):
            identifier = row["id"].strip()
            code_hash = fingerprint(row["code"])
            label = row["label"].strip()

            id_locations[identifier].append(
                (split, row_number, code_hash, label)
            )
            code_locations[code_hash].append(
                (split, row_number, identifier, label)
            )

    duplicate_id_groups = {
        key: locations
        for key, locations in id_locations.items()
        if len(locations) > 1
    }

    for identifier, locations in duplicate_id_groups.items():
        if len({item[3] for item in locations}) > 1:
            id_conflicts.append(identifier)

    duplicate_code_groups = {
        key: locations
        for key, locations in code_locations.items()
        if len(locations) > 1
    }

    cross_split_code_groups = {
        key: locations
        for key, locations in duplicate_code_groups.items()
        if len({item[0] for item in locations}) > 1
    }

    for code_hash, locations in duplicate_code_groups.items():
        if len({item[3] for item in locations}) > 1:
            code_label_conflicts.append(code_hash)

    print("=" * 65)
    print("CODEGUARDIAN DUPLICATE AND LEAKAGE AUDIT")
    print("=" * 65)

    print(f"Total split records: {sum(map(len, split_records.values()))}")
    print(f"Unique IDs: {len(id_locations)}")
    print(f"IDs repeated across splits/files: {len(duplicate_id_groups)}")
    print(f"Repeated exact-code groups: {len(duplicate_code_groups)}")
    print(f"Exact-code groups crossing splits: {len(cross_split_code_groups)}")
    print(f"Repeated-code groups with conflicting labels: {len(code_label_conflicts)}")
    print(f"Repeated-ID groups with conflicting labels: {len(id_conflicts)}")

    for code_hash, locations in list(cross_split_code_groups.items())[:5]:
        print(f"\nCross-split example: {code_hash[:12]}")
        for split, row, identifier, label in locations:
            print(
                f"  {split}, CSV row {row}, ID={identifier}, label={label}"
            )

    master = read_csv("codeguardian_dataset_v2.csv")
    combined = [
        row
        for split in SPLITS
        for row in split_records[split]
    ]

    def record_signature(row):
        return tuple(sorted(row.items()))

    master_signatures = [record_signature(row) for row in master]
    split_signatures = [record_signature(row) for row in combined]

    master_counts = defaultdict(int)
    split_counts = defaultdict(int)

    for signature in master_signatures:
        master_counts[signature] += 1
    for signature in split_signatures:
        split_counts[signature] += 1

    print("\n" + "-" * 65)
    print(f"Master CSV rows: {len(master)}")
    print(f"Combined split rows: {len(combined)}")
    print(
        "Master and splits contain identical record multisets:",
        master_counts == split_counts
    )
    print("\nAudit complete. No files were modified.")

if __name__ == "__main__":
    main()
