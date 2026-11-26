
import ast
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


LANGUAGE_ALIASES = {
    "py": "python",
    "python3": "python",
    "c++": "cpp",
    "cxx": "cpp",
    "js": "javascript",
    "jsx": "javascript",
    "ts": "typescript",
    "tsx": "typescript",
    "cs": "csharp",
}

EXTENSIONS = {
    "python": ".py",
    "c": ".c",
    "cpp": ".cpp",
    "java": ".java",
    "javascript": ".js",
    "typescript": ".ts",
    "csharp": ".cs",
    "go": ".go",
    "rust": ".rs",
    "ruby": ".rb",
    "php": ".php",
    "kotlin": ".kt",
    "swift": ".swift",
    "sql": ".sql",
}


def normalize_language(language: str) -> str:
    value = language.strip().lower()
    return LANGUAGE_ALIASES.get(value, value)


def diagnostic(
    tool: str,
    severity: str,
    message: str,
    line: int | None = None,
    rule: str | None = None,
) -> dict:
    return {
        "tool": tool,
        "severity": severity,
        "message": message,
        "line": line,
        "rule": rule,
    }


def _run_command(command: list[str], timeout: int = 8):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result
    except (OSError, subprocess.TimeoutExpired):
        return None


def analyze_code(code: str, language: str) -> dict:
    lang = normalize_language(language)
    findings = []
    tools_run = []
    available = False

    if lang not in EXTENSIONS:
        return {
            "language": lang,
            "analysis_available": False,
            "tools_run": [],
            "findings": [],
            "message": "This language is not configured.",
        }

    # Python syntax validation uses the Python AST parser.
    if lang == "python":
        try:
            ast.parse(code)
            available = True
            tools_run.append("Python AST")
        except SyntaxError as exc:
            available = True
            tools_run.append("Python AST")
            findings.append(
                diagnostic(
                    "Python AST",
                    "error",
                    exc.msg,
                    exc.lineno,
                    "syntax-error",
                )
            )

        # Ruff is optional; report when it is installed.
        ruff = shutil.which("ruff")
        if ruff:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "review.py"
                path.write_text(code, encoding="utf-8")
                result = _run_command([
                    ruff, "check", "--output-format", "json", str(path)
                ])

                if result is not None:
                    available = True
                    tools_run.append("Ruff")
                    try:
                        for item in json.loads(result.stdout or "[]"):
                            findings.append(
                                diagnostic(
                                    "Ruff",
                                    "warning",
                                    item.get("message", "Finding"),
                                    item.get("location", {}).get("row"),
                                    item.get("code"),
                                )
                            )
                    except (ValueError, TypeError):
                        pass

        bandit = shutil.which("bandit")
        if bandit:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / "review.py"
                path.write_text(code, encoding="utf-8")
                result = _run_command([
                    bandit, "-f", "json", str(path)
                ])

                if result is not None:
                    tools_run.append("Bandit")
                    try:
                        report = json.loads(result.stdout or "{}")
                        for item in report.get("results", []):
                            findings.append(
                                diagnostic(
                                    "Bandit",
                                    item.get("issue_severity", "warning").lower(),
                                    item.get("issue_text", "Security finding"),
                                    item.get("line_number"),
                                    item.get("test_id"),
                                )
                            )
                    except (ValueError, TypeError):
                        pass

    # JavaScript / TypeScript static analysis is optional.
    elif lang in {"javascript", "typescript"}:
        eslint = shutil.which("eslint")
        if eslint:
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / (
                    "review.ts" if lang == "typescript" else "review.js"
                )
                path.write_text(code, encoding="utf-8")
                result = _run_command([
                    eslint, "--no-config-lookup", "--no-ignore",
                    "--format", "json", str(path)
                ])

                if result is not None:
                    available = True
                    tools_run.append("ESLint")
                    try:
                        reports = json.loads(result.stdout or "[]")
                        for report in reports:
                            for item in report.get("messages", []):
                                findings.append(
                                    diagnostic(
                                        "ESLint",
                                        "error" if item.get("severity") == 2
                                        else "warning",
                                        item.get("message", "Finding"),
                                        item.get("line"),
                                        item.get("ruleId"),
                                    )
                                )
                    except (ValueError, TypeError):
                        pass

    # For other languages, report honestly until a configured analyzer
    # is available. Never claim that an analyzer ran when it did not.
    return {
        "language": lang,
        "analysis_available": available,
        "tools_run": tools_run,
        "findings": findings,
        "message": (
            "Analysis completed with the listed tools."
            if available
            else "No configured analyzer is available for this language."
        ),
    }
