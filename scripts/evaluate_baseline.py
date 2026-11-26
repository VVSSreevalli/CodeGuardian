
from pathlib import Path

import pandas as pd
import joblib

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix


ROOT = Path(__file__).resolve().parent.parent

TEST_FILE = ROOT / "datasets" / "raw" / "CodeGuardian_Dataset" / "test.csv"
MODEL_FILE = ROOT / "models" / "tfidf_logistic_regression.joblib"


def main():
    print("Loading trained model and test dataset...")

    model = joblib.load(MODEL_FILE)
    test_df = pd.read_csv(TEST_FILE)

    X_test = test_df["code"].astype(str)
    y_test = test_df["label"].astype(str)

    print(f"Test examples: {len(test_df)}")
    print("\nEvaluating model on unseen test data...")

    predictions = model.predict(X_test)

    print(f"\nTest Accuracy: {accuracy_score(y_test, predictions):.4f}")

    print("\nClassification Report:")
    print(
        classification_report(
            y_test,
            predictions,
            zero_division=0
        )
    )

    labels = model.named_steps["classifier"].classes_

    print("Confusion Matrix (rows = actual, columns = predicted):")
    print("Labels:", list(labels))
    print(confusion_matrix(y_test, predictions, labels=labels))


if __name__ == "__main__":
    main()
