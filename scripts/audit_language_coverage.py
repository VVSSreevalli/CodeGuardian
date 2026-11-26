
import csv
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"
SPLITS = ["train.csv", "validation.csv", "test.csv"]

def main():
    records = []

    for filename in SPLITS:
        matches = list(DATASET_ROOT.rglob(filename))
        if len(matches) != 1:
            raise FileNotFoundError(
                f"Expected one {filename}; found {len(matches)}"
            )

        with matches[0].open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            records.extend(csv.DictReader(file))

    languages = sorted({row["language"].strip() for row in records})
    labels = sorted({row["label"].strip() for row in records})

    print("Total records:", len(records))
    print("Languages:", len(languages))
    print("Labels:", len(labels))

    print("\nRecords per language:")
    language_counts = Counter(row["language"].strip() for row in records)
    for language in languages:
        print(f"  {language}: {language_counts[language]}")

    print("\nLanguage x label counts:")
    print(f"{'Language':<14}", end="")
    for label in labels:
        print(f"{label[:17]:>19}", end="")
    print()

    for language in languages:
        print(f"{language:<14}", end="")
        for label in labels:
            count = sum(
                1 for row in records
                if row["language"].strip() == language
                and row["label"].strip() == label
            )
            print(f"{count:>19}", end="")
        print()

    print("\nCoverage audit complete. No files were modified.")

if __name__ == "__main__":
    main()
