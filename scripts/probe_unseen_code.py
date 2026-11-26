
from pathlib import Path
import joblib

ROOT = Path(__file__).resolve().parent.parent
MODEL_FILE = ROOT / "models" / "tfidf_logistic_regression.joblib"

model = joblib.load(MODEL_FILE)

examples = [
    (
        "SQL injection risk",
        '''query = "SELECT * FROM users WHERE name = '" + username + "'"'''
    ),
    (
        "Parameterized SQL",
        '''cursor.execute("SELECT * FROM users WHERE name = ?", (username,))'''
    ),
    (
        "Possible index bug",
        '''for i in range(len(items) + 1):
    print(items[i])'''
    ),
    (
        "Nested-loop performance",
        '''for a in items:
    for b in items:
        print(a, b)'''
    ),
    (
        "Simple clean calculation",
        '''def add(a, b):
    return a + b'''
    ),
]

print("Testing on manually written code snippets")
print("-" * 55)

for name, code in examples:
    prediction = model.predict([code])[0]
    probabilities = model.predict_proba([code])[0]
    confidence = max(probabilities) * 100

    print(f"\nExample: {name}")
    print(f"Predicted label: {prediction}")
    print(f"Model confidence: {confidence:.2f}%")
    print(f"Code:\n{code}")
