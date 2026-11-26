
import csv
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"

SPLITS = ["train.csv", "validation.csv", "test.csv"]

EXPECTED_LABELS = {
    "Bug",
    "Vulnerability",
    "Correct",
    "Smell",
    "Performance Issue",
}

def find_file(filename):
    matches = list(DATASET_ROOT.rglob(filename))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {filename}; found {len(matches)}"
        )
    return matches[0]

def main():
    all_records = []
    problems = []

    for filename in SPLITS:
        with find_file(filename).open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            records = list(csv.DictReader(file))

        all_records.extend(records)

        labels = Counter(row["label"].strip() for row in records)
        tasks = Counter(row["task"].strip() for row in records)
        severities = Counter(row["severity"].strip() for row in records)

        print(f"\nFILE: {filename}")
        print("Labels:", dict(labels))
        print("Tasks:", dict(tasks))
        print("Severities:", dict(severities))

        unexpected_labels = set(labels) - EXPECTED_LABELS
        if unexpected_labels:
            problems.append(
                f"{filename}: unexpected labels {sorted(unexpected_labels)}"
            )

    print("\n" + "=" * 60)
    print("COMBINED DATASET CONSISTENCY CHECK")
    print("=" * 60)

    label_task_pairs = Counter(
        (row["label"].strip(), row["task"].strip())
        for row in all_records
    )

    print("\nLabel/task combinations:")
    for (label, task), count in sorted(label_task_pairs.items()):
        print(f"  {label!r} + {task!r}: {count}")

    print("\nSeverity values:")
    print(dict(Counter(row["severity"].strip() for row in all_records)))

    print("\nIssue types:")
    print(dict(Counter(row["issue_type"].strip() for row in all_records)))

    print("\nExamples of Correct records:")
    correct_examples = [
        row for row in all_records
        if row["label"].strip() == "Correct"
    ]

    for row in correct_examples[:3]:
        print(f"\nID: {row['id']}")
        print(f"Task: {row['task']}")
        print(f"Issue type: {row['issue_type']}")
        print(f"Severity: {row['severity']}")
        print(f"Explanation: {row['explanation'][:200]}")

    if problems:
        print("\nPOTENTIAL PROBLEMS:")
        for problem in problems:
            print("-", problem)
    else:
        print("\nNo unexpected label names found.")

    print("\nAudit complete. No files were modified.")

if __name__ == "__main__":
    main()
