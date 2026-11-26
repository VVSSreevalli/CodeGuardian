
import csv
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"
RANDOM_SEED = 42

def main():
    matches = list(DATASET_ROOT.rglob("train.csv"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected one train.csv; found {len(matches)}"
        )

    with matches[0].open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        records = list(csv.DictReader(file))

    random.seed(RANDOM_SEED)
    labels = sorted({row["label"].strip() for row in records})

    for label in labels:
        examples = [
            row for row in records
            if row["label"].strip() == label
        ]
        selected = random.sample(examples, min(2, len(examples)))

        print("\n" + "=" * 75)
        print(f"LABEL: {label} | Showing {len(selected)} examples")
        print("=" * 75)

        for row in selected:
            print(f"\nID: {row['id']}")
            print(f"Language: {row['language']}")
            print(f"Task: {row['task']}")
            print(f"Issue type: {row['issue_type']}")
            print(f"Severity: {row['severity']}")
            print(f"Source: {row['source']}")

            print("\nOriginal code:")
            print(row["code"][:1200])

            print("\nExplanation:")
            print(row["explanation"][:600])

            print("\nProposed fixed code:")
            print(row["fixed_code"][:1200])

            print("\nFix explanation:")
            print(row["fix_explanation"][:400])

    print("\nInspection finished. No files were modified.")

if __name__ == "__main__":
    main()
