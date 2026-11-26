
from pathlib import Path

import pandas as pd
import joblib

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, classification_report


# Project paths
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "datasets" / "raw" / "CodeGuardian_Dataset"
MODEL_DIR = ROOT / "models"

TRAIN_FILE = DATA_DIR / "train.csv"
VALIDATION_FILE = DATA_DIR / "validation.csv"


def main():
    print("Loading CodeGuardian dataset...")

    train_df = pd.read_csv(TRAIN_FILE)
    validation_df = pd.read_csv(VALIDATION_FILE)

    # Check the required columns
    required_columns = {"code", "label"}

    if not required_columns.issubset(train_df.columns):
        raise ValueError("Training CSV is missing code or label columns.")

    if not required_columns.issubset(validation_df.columns):
        raise ValueError("Validation CSV is missing code or label columns.")

    # Prepare training and validation data
    X_train = train_df["code"].astype(str)
    y_train = train_df["label"].astype(str)

    X_val = validation_df["code"].astype(str)
    y_val = validation_df["label"].astype(str)

    print(f"Training examples: {len(X_train)}")
    print(f"Validation examples: {len(X_val)}")
    print("\nTraining the baseline model...")

    # TF-IDF converts code into numerical features.
    # Logistic Regression learns to classify the code.
    model = Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                lowercase=False,
                token_pattern=r"(?u)\b\w+\b",
                ngram_range=(1, 2),
                max_features=50000
            )
        ),
        (
            "classifier",
            LogisticRegression(
                max_iter=1000,
                random_state=42
            )
        )
    ])

    model.fit(X_train, y_train)

    print("\nEvaluating on validation data...")
    predictions = model.predict(X_val)

    accuracy = accuracy_score(y_val, predictions)

    print(f"\nValidation Accuracy: {accuracy:.4f}")
    print("\nClassification Report:")
    print(classification_report(y_val, predictions, zero_division=0))

    # Save the trained model without changing the original dataset.
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_DIR / "tfidf_logistic_regression.joblib"
    joblib.dump(model, model_path)

    print(f"\nModel saved successfully:\n{model_path}")
    print("\nBaseline training completed.")


if __name__ == "__main__":
    main()
