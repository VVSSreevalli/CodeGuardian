# CodeGuardian — AI-Powered Code Review and Bug Detection

CodeGuardian is an AI-powered code review system integrated with Visual Studio Code. It combines the CodeT5+ transformer model with static analysis techniques to identify potential bugs, vulnerabilities, code smells, and performance issues.

## Features

- **AI-Based Code Classification:** Uses a fine-tuned CodeT5+ model to classify source code into five categories.
- **Static Code Analysis:** Uses Python AST, Ruff, and Bandit for additional code analysis.
- **Automatic Code Review:** Reviews code automatically after a short delay.
- **Manual Code Review:** Allows users to trigger reviews using `Ctrl + Shift + G`.
- **Candidate Fix Preview:** Allows developers to inspect proposed code changes before applying them.
- **VS Code Integration:** Displays review results and diagnostics directly in the editor.

## Classification Categories

1. Bug
2. Vulnerability
3. Correct
4. Code Smell
5. Performance Issue

## Technology Stack

| Component | Technologies |
|-----------|--------------|
| AI Model | CodeT5+ |
| Backend | Python, FastAPI |
| Machine Learning | PyTorch, Transformers |
| Static Analysis | Python AST, Ruff, Bandit |
| Extension | TypeScript, Visual Studio Code |
| Data Processing | Pandas, Scikit-learn |

## Dataset

- Total samples: 10,000
- Programming languages: 14
- Training samples: 7,970
- Validation samples: 1,008
- Testing samples: 1,022
- Classification categories: 5

## System Architecture

1. **User Interface Layer:** VS Code extension for code submission and result display.
2. **Backend Layer:** FastAPI processes review requests.
3. **AI Model Layer:** CodeT5+ performs code classification.
4. **Static Analysis Layer:** AST, Ruff, and Bandit provide additional analysis.
5. **Fix Suggestion Layer:** Generates candidate repairs for developer inspection.
6. **Result Display Layer:** Presents diagnostics and candidate fixes in VS Code.

## Project Structure

```text
CodeGuardian/
├── backend/
├── codeguardian-extension/
├── datasets/
│   └── raw/
├── models/
│   ├── codet5p_best/
│   └── tfidf_logistic_regression.joblib
├── scripts/
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/VVSSreevalli/CodeGuardian.git
cd CodeGuardian
```

### 2. Install Python Dependencies

```bash
python -m venv .venv
```

Activate the environment and install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Obtain the Model Checkpoint

The fine-tuned CodeT5+ checkpoint is hosted separately from the GitHub source repository.

Download the checkpoint and place its files inside:

```text
models/codet5p_best/
```

### 4. Start the Backend

```bash
python -m uvicorn backend.main:app --reload
```

### 5. Access API Documentation

Open:

```text
http://127.0.0.1:8000/docs
```

### 6. Run the VS Code Extension

1. Open the `codeguardian-extension` folder in Visual Studio Code.
2. Install the extension dependencies.
3. Compile the extension.
4. Press `F5` to launch the Extension Development Host.
5. Open a source-code file and trigger CodeGuardian review.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Backend and model health |
| POST | `/review` | Reviews submitted source code |

## Future Enhancements

- Improved classification accuracy.
- Expanded programming language support.
- More reliable automated code repair.
- Enhanced static analysis capabilities.
- Support for additional development environments.

## Project Information

**Project:** CodeGuardian  
**Domain:** Artificial Intelligence and Machine Learning  
**Integration:** Visual Studio Code  
**Model:** Fine-tuned CodeT5+
