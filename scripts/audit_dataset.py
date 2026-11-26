
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets" / "raw"

EXPECTED_FILES = [
    "train.csv",
    "validation.csv",
    "test.csv",
    "train.jsonl",
    "validation.jsonl",
    "test.jsonl",
    "codeguardian_dataset_v2.csv",
    "dataset_metadata.json",
    "README.txt",
]

print("=" * 60)
print("CODEGUARDIAN DATASET FILE AUDIT")
print("=" * 60)
print(f"Project:  {PROJECT_ROOT}")
print(f"Dataset:  {DATASET_ROOT}\n")

if not DATASET_ROOT.is_dir():
    raise SystemExit("ERROR: datasets/raw directory does not exist.")

files_by_name = {
    path.name: path
    for path in DATASET_ROOT.rglob("*")
    if path.is_file()
}

missing = []

for filename in EXPECTED_FILES:
    path = files_by_name.get(filename)

    if path is None:
        print(f"[MISSING] {filename}")
        missing.append(filename)
    else:
        print(f"[FOUND]   {filename} ({path.stat().st_size:,} bytes)")

print("\n" + "=" * 60)

if missing:
    print(f"CHECK FAILED: {len(missing)} file(s) missing.")
    raise SystemExit(1)

print("SUCCESS: All nine expected files are present.")
print("No dataset files were modified.")
print("=" * 60)
