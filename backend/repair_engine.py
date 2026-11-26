
import re
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    BASE_DIR
    / "datasets"
    / "raw"
    / "CodeGuardian_Dataset"
    / "train.csv"
)

# Conservative starting thresholds.
MIN_SIMILARITY = 0.55
MIN_WORD_SIMILARITY = 0.20

# Load only usable repair examples.
data = pd.read_csv(DATASET_PATH).fillna("")

required_columns = {
    "language",
    "code",
    "fixed_code",
    "fix_explanation",
    "issue_type",
    "label",
}

missing_columns = required_columns - set(data.columns)
if missing_columns:
    raise ValueError(
        f"Dataset is missing columns: {sorted(missing_columns)}"
    )

data["language"] = data["language"].astype(str).str.lower().str.strip()
data["code"] = data["code"].astype(str)
data["fixed_code"] = data["fixed_code"].astype(str)

data = data[
    data["code"].str.strip().ne("")
    & data["fixed_code"].str.strip().ne("")
    & data["language"].ne("")
].copy()

# Reset indices so rows align with the vector matrices.
data.reset_index(drop=True, inplace=True)

if data.empty:
    raise ValueError("No usable repair examples were found.")

# Word-level similarity captures shared identifiers and terms.
word_vectorizer = TfidfVectorizer(
    analyzer="word",
    token_pattern=r"(?u)\b\w+\b",
    ngram_range=(1, 2),
    sublinear_tf=True,
    max_features=50000,
)

# Character-level similarity captures syntax and code fragments.
char_vectorizer = TfidfVectorizer(
    analyzer="char",
    ngram_range=(2, 5),
    sublinear_tf=True,
    max_features=50000,
)

word_matrix = word_vectorizer.fit_transform(data["code"])
char_matrix = char_vectorizer.fit_transform(data["code"])


def _result(
    *,
    fixed_code=None,
    explanation=None,
    similarity=0.0,
    word_similarity=0.0,
    source="unavailable",
    matched_issue_type=None,
    matched_label=None,
    warning="",
):
    return {
        "fixed_code": fixed_code,
        "explanation": explanation,
        "similarity": round(float(similarity), 3),
        "word_similarity": round(float(word_similarity), 3),
        "source": source,
        "matched_issue_type": matched_issue_type,
        "matched_label": matched_label,
        "warning": warning,
    }


def find_repair_candidate(code: str, language: str) -> dict:
    """
    Retrieve a repair example for the same programming language.

    This function does not generate a new fix. A retrieved fix may
    be unsuitable for the submitted program and requires review.
    """
    code = code.strip()
    language = language.lower().strip()

    if not code:
        return _result(warning="No code was provided.")

    candidates = data[data["language"] == language]

    if candidates.empty:
        return _result(
            warning=(
                f"No repair examples are available for "
                f"language '{language}'."
            )
        )

    # Match the query against examples in the same language.
    indices = candidates.index.to_list()

    query_word = word_vectorizer.transform([code])
    query_char = char_vectorizer.transform([code])

    word_scores = cosine_similarity(
        query_word, word_matrix[indices]
    ).ravel()

    char_scores = cosine_similarity(
        query_char, char_matrix[indices]
    ).ravel()

    # Character similarity helps with code syntax; word similarity
    # helps distinguish shared names and meaningful terms.
    scores = 0.65 * char_scores + 0.35 * word_scores

    # Prefer a genuinely changed repair example.
    changed = candidates["code"].str.strip().to_numpy() != (
        candidates["fixed_code"].str.strip().to_numpy()
    )

    eligible_positions = [
        i for i, is_changed in enumerate(changed) if is_changed
    ]

    if not eligible_positions:
        return _result(
            warning="No changed repair examples are available."
        )

    best_position = max(
        eligible_positions,
        key=lambda i: scores[i],
    )

    similarity = float(scores[best_position])
    word_similarity = float(word_scores[best_position])

    if (
        similarity < MIN_SIMILARITY
        or word_similarity < MIN_WORD_SIMILARITY
    ):
        return _result(
            similarity=similarity,
            word_similarity=word_similarity,
            warning=(
                "No sufficiently similar repair example was found. "
                "No fix is being suggested."
            ),
        )

    best_row = candidates.iloc[best_position]
    candidate_fix = str(best_row["fixed_code"]).strip()

    # Remove a dataset-only marker, if present.
    candidate_fix = re.sub(
        r"\A# CodeGuardian sample \d+[ \t]*(?:\r?\n|$)",
        "",
        candidate_fix,
    )

    if not candidate_fix or candidate_fix == code:
        return _result(
            similarity=similarity,
            word_similarity=word_similarity,
            warning="The retrieved candidate is not a useful change.",
        )

    explanation = str(best_row["fix_explanation"]).strip()

    if not explanation:
        explanation = (
            "Retrieved a repair example with similar source code. "
            "The dataset does not provide a repair explanation."
        )

    return _result(
        fixed_code=candidate_fix,
        explanation=explanation,
        similarity=similarity,
        word_similarity=word_similarity,
        source="similar_dataset_example",
        matched_issue_type=str(best_row["issue_type"]),
        matched_label=str(best_row["label"]),
        warning=(
            "This is a retrieved example, not a generated or verified "
            "repair. It may replace code with an unsuitable version. "
            "Review the complete candidate and test it before applying."
        ),
    )
