
import ast
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from backend.analyzers import analyze_code

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models" / "codet5p_best"

app = FastAPI(
    title="CodeGuardian API",
    description="AI-powered code review and repair suggestions",
    version="1.2.0",
)

LABELS = [
    "Bug",
    "Correct",
    "Performance Issue",
    "Smell",
    "Vulnerability",
]


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=20000)
    language: str = "Python"


# Load the local CodeT5+ classification model.
tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_DIR),
    local_files_only=True,
)

model = AutoModelForSeq2SeqLM.from_pretrained(
    str(MODEL_DIR),
    local_files_only=True,
)

model.eval()


def normalize_prediction(text: str) -> str:
    cleaned = text.strip().lower().replace("_", " ")
    cleaned = cleaned.strip(" \t\n.:;,'\"`")

    for label in sorted(LABELS, key=len, reverse=True):
        if (
            cleaned == label.lower()
            or cleaned.startswith(label.lower())
        ):
            return label

    return "Unknown"


def validate_python_syntax(code: str) -> tuple[bool, str]:
    try:
        ast.parse(code)
        return True, "Python syntax is valid."
    except SyntaxError as exc:
        return (
            False,
            f"Python syntax error at line {exc.lineno}: {exc.msg}",
        )


@app.get("/")
def home():
    return {
        "message": "CodeGuardian API is running",
        "status": "ready",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model_loaded": True,
        "device": str(next(model.parameters()).device),
    }


@app.post("/review")
def review_code(request: CodeRequest):
    code = request.code.strip()
    language = request.language.strip()

    if not code:
        raise HTTPException(
            status_code=400,
            detail="Please provide code to review.",
        )

    # Classify the submitted code using the local model.
    try:
        prompt = (
            "Classify the following code into exactly one label: "
            "Bug, Correct, Performance Issue, Smell, Vulnerability.\n"
            f"Language: {language}\n"
            f"Code:\n{code}\n"
            "Label:"
        )

        inputs = tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=256,
        )

        with torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=16,
                num_beams=1,
            )

        raw_prediction = tokenizer.decode(
            output[0],
            skip_special_tokens=True,
        ).strip()

        prediction = normalize_prediction(raw_prediction)

        # Run the configured static analyzers.
        analysis = analyze_code(code, language)

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Review failed: {exc}",
        ) from exc

    # Initialize the repair response.
    candidate_fix = None
    fix_explanation = None
    fix_source = "unavailable"
    repair_error = None
    warning = "No repair suggestion is available."
    fix_syntax_valid = None
    fix_syntax_message = "No candidate fix is available."

    # The repair provider is imported only when needed.
    try:
        from backend.repair_generator import generate_repair

        candidate_fix = generate_repair(
            code=code,
            language=language,
            findings=analysis.get("findings", []),
        )

        if not candidate_fix.strip():
            candidate_fix = None
            warning = "The repair provider returned empty code."

        elif candidate_fix.strip() == code:
            candidate_fix = None
            warning = "No changes were proposed."

        else:
            fix_source = "Gemini API"
            fix_explanation = (
                "AI-generated repair. Review and test before applying."
            )
            warning = (
                "The proposed repair has not been proven "
                "behaviorally correct."
            )

    except Exception as exc:
        repair_error = str(exc)
        warning = "Repair generation failed. Check repair_error."

    # Validate Python syntax before offering a generated repair.
    if candidate_fix is not None:
        if language.lower() in {"python", "python3"}:
            fix_syntax_valid, fix_syntax_message = (
                validate_python_syntax(candidate_fix)
            )

            if not fix_syntax_valid:
                candidate_fix = None
                fix_explanation = None
                warning = (
                    "Generated repair rejected: "
                    + fix_syntax_message
                )
        else:
            fix_syntax_message = (
                "Syntax validation is not configured for this language."
            )

    return {
        "language": language,
        "prediction": prediction,
        "raw_prediction": raw_prediction,
        "explanation": (
            f"CodeT5+ predicted: {prediction}. "
            "This is an AI prediction, not proof of correctness."
        ),
        "fixed_code": candidate_fix,
        "fix_explanation": fix_explanation,
        "fix_source": fix_source,
        "similarity": None,
        "matched_issue_type": None,
        "matched_label": None,
        "fix_syntax_valid": fix_syntax_valid,
        "fix_syntax_message": fix_syntax_message,
        "warning": warning,
        "repair_error": repair_error,
        "static_analysis": analysis,
        "diagnostics": analysis.get("findings", []),
        "analysis_available": analysis.get(
            "analysis_available", False
        ),
    }
