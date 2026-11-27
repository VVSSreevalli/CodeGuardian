import * as vscode from "vscode";

interface DiagnosticFinding {
    tool: string;
    severity: string;
    message: string;
    line: number | null;
    rule: string | null;
}

interface ReviewResponse {
    language: string;
    prediction: string;
    raw_prediction: string;
    explanation: string;
    fixed_code: string | null;
    fix_explanation: string | null;
    fix_source: string;
    similarity: number | null;
    matched_issue_type: string | null;
    matched_label: string | null;
    fix_syntax_valid: boolean | null;
    fix_syntax_message: string;
    warning: string | null;
    repair_error?: string | null;
    static_analysis?: {
        language: string;
        analysis_available: boolean;
        tools_run: string[];
        findings: DiagnosticFinding[];
        message: string;
    };
    diagnostics?: DiagnosticFinding[];
    analysis_available?: boolean;
}

interface SavedFix {
    code: string;
    language: string;
    version: number;
}

const API_URL = "http://127.0.0.1:8000/review";
const DEBOUNCE_MS = 5000;
const MAX_CODE_LENGTH = 20000;

export function activate(context: vscode.ExtensionContext) {
    const diagnosticCollection =
        vscode.languages.createDiagnosticCollection("CodeGuardian");

    const output = vscode.window.createOutputChannel("CodeGuardian");

    const pendingTimers = new Map<
        string,
        ReturnType<typeof setTimeout>
    >();

    const latestFixes = new Map<string, SavedFix>();

    context.subscriptions.push(diagnosticCollection, output);

    const statusBar = vscode.window.createStatusBarItem(
        vscode.StatusBarAlignment.Right,
        100
    );

    statusBar.command = "codeguardian.viewLatestFix";
    statusBar.tooltip = "View the latest CodeGuardian suggested fix";
    context.subscriptions.push(statusBar);

    function uriKey(document: vscode.TextDocument): string {
        return document.uri.toString();
    }

    // Normalize line endings and trailing whitespace before comparison.
    function normalizeCodeForComparison(code: string): string {
        return code
            .replace(/\r\n/g, "\n")
            .split("\n")
            .map(line => line.trimEnd())
            .join("\n")
            .trim();
    }

    function isCleanPrediction(prediction: string): boolean {
        const value = prediction.toLowerCase().replace(/[ _-]+/g, "");

        return [
            "clean",
            "correct",
            "noissue",
            "noissues"
        ].includes(value);
    }

    function getFindings(
        result: ReviewResponse
    ): DiagnosticFinding[] {
        return result.diagnostics ??
            result.static_analysis?.findings ??
            [];
    }

    function getCandidateCode(
        result: ReviewResponse
    ): string | null {
        if (!result.fixed_code?.trim()) {
            return null;
        }

        const candidate = result.fixed_code.replace(
            /^# CodeGuardian sample \d+\s*\r?\n/,
            ""
        );

        return candidate.trim() ? candidate : null;
    }

    function hasMeaningfulFix(
        originalCode: string,
        candidateCode: string | null
    ): boolean {
        if (!candidateCode) {
            return false;
        }

        return normalizeCodeForComparison(originalCode) !==
            normalizeCodeForComparison(candidateCode);
    }

    function makeDiagnostics(
        document: vscode.TextDocument,
        findings: DiagnosticFinding[],
        startLine = 0,
        endLine = document.lineCount - 1
    ): vscode.Diagnostic[] {
        const diagnostics: vscode.Diagnostic[] = [];

        for (const finding of findings) {
            if (
                finding.line == null ||
                !Number.isInteger(finding.line) ||
                finding.line < 1
            ) {
                continue;
            }

            const lineNumber = startLine + finding.line - 1;

            if (
                lineNumber < startLine ||
                lineNumber > endLine ||
                lineNumber >= document.lineCount
            ) {
                continue;
            }

            const line = document.lineAt(lineNumber);

            let severity: vscode.DiagnosticSeverity;

            switch (finding.severity.toLowerCase()) {
                case "critical":
                case "high":
                case "error":
                    severity = vscode.DiagnosticSeverity.Error;
                    break;

                case "low":
                case "info":
                case "information":
                    severity =
                        vscode.DiagnosticSeverity.Information;
                    break;

                case "hint":
                    severity = vscode.DiagnosticSeverity.Hint;
                    break;

                default:
                    severity = vscode.DiagnosticSeverity.Warning;
            }

            const ruleSuffix = finding.rule
                ? ` · ${finding.rule}`
                : "";

            const diagnostic = new vscode.Diagnostic(
                line.range,
                `[${finding.tool}${ruleSuffix}] ${finding.message}`,
                severity
            );

            diagnostic.source = "CodeGuardian";
            diagnostics.push(diagnostic);
        }

        return diagnostics;
    }

    function updateStatusBar() {
        const editor = vscode.window.activeTextEditor;

        if (!editor) {
            statusBar.hide();
            return;
        }

        const key = uriKey(editor.document);
        const fix = latestFixes.get(key);

        if (fix && fix.version === editor.document.version) {
            statusBar.text = "$(wrench) CodeGuardian: View Fix";
            statusBar.show();
            return;
        }

        if (pendingTimers.has(key)) {
            statusBar.text = "$(sync~spin) CodeGuardian: Waiting...";
            statusBar.show();
            return;
        }

        statusBar.hide();
    }

    async function openFix(document: vscode.TextDocument) {
        const fix = latestFixes.get(uriKey(document));

        if (!fix || fix.version !== document.version) {
            vscode.window.showInformationMessage(
                "CodeGuardian: No current suggested fix is available. " +
                "Wait for automatic analysis to finish."
            );
            return;
        }

        const fixDocument = await vscode.workspace.openTextDocument({
            content: fix.code,
            language: fix.language
        });

        await vscode.window.showTextDocument(fixDocument, {
            preview: true,
            viewColumn: vscode.ViewColumn.Beside
        });
    }

    const viewFixCommand = vscode.commands.registerCommand(
        "codeguardian.viewLatestFix",
        async () => {
            const editor = vscode.window.activeTextEditor;

            if (!editor) {
                vscode.window.showInformationMessage(
                    "CodeGuardian: Open the source file first."
                );
                return;
            }

            await openFix(editor.document);
        }
    );

    context.subscriptions.push(viewFixCommand);

    async function requestReview(
        document: vscode.TextDocument,
        code: string
    ): Promise<ReviewResponse> {
        const response = await fetch(API_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json"
            },
            body: JSON.stringify({
                code,
                language: document.languageId
            })
        });

        if (!response.ok) {
            const message = await response.text();

            throw new Error(
                `API returned ${response.status}: ${message}`
            );
        }

        return await response.json() as ReviewResponse;
    }

    // Automatically review five seconds after the latest edit.
    async function runAutomaticReview(
        document: vscode.TextDocument,
        expectedVersion: number
    ) {
        const key = uriKey(document);

        if (
            document.isClosed ||
            document.version !== expectedVersion
        ) {
            return;
        }

        const code = document.getText();

        if (!code.trim()) {
            diagnosticCollection.delete(document.uri);
            latestFixes.delete(key);
            updateStatusBar();
            return;
        }

        if (code.length > MAX_CODE_LENGTH) {
            output.appendLine(
                `[Auto Review] Skipped ${document.fileName}: ` +
                `file exceeds ${MAX_CODE_LENGTH} characters.`
            );

            vscode.window.setStatusBarMessage(
                "CodeGuardian: File too large for automatic review",
                5000
            );

            return;
        }

        output.appendLine(
            `[Auto Review] Analysing ${document.fileName} ` +
            `(${document.languageId}), version ${expectedVersion}.`
        );

        try {
            const result = await requestReview(document, code);

            // Ignore results for an older version of the document.
            if (
                document.isClosed ||
                document.version !== expectedVersion
            ) {
                output.appendLine(
                    "[Auto Review] Ignored an outdated response."
                );
                return;
            }

            const findings = getFindings(result);
            const diagnostics = makeDiagnostics(document, findings);

            diagnosticCollection.set(
                document.uri,
                diagnostics
            );

            const candidate = getCandidateCode(result);
            const differentFix = hasMeaningfulFix(code, candidate);

            // Never show a fix option if the candidate is identical.
            if (differentFix && candidate) {
                latestFixes.set(key, {
                    code: candidate,
                    language: document.languageId,
                    version: expectedVersion
                });
            } else {
                latestFixes.delete(key);

                if (candidate) {
                    output.appendLine(
                        "[Auto Review] Repair matches the original code. " +
                        "Hiding redundant View Fix."
                    );
                }
            }

            updateStatusBar();

            output.appendLine(
                `[Auto Review] Prediction: ${result.prediction}`
            );

            output.appendLine(
                `[Auto Review] Editor diagnostics: ${diagnostics.length}`
            );

            output.appendLine(
                `[Auto Review] Fix source: ${result.fix_source ?? "Unknown"}`
            );

            if (result.repair_error) {
                output.appendLine(
                    `[Auto Review] Repair error: ${result.repair_error}`
                );
            }

            if (differentFix && candidate) {
                const action =
                    await vscode.window.showInformationMessage(
                        `CodeGuardian: ${result.prediction}. ` +
                        "A candidate fix is ready to inspect.",
                        "View Fix"
                    );

                if (
                    action === "View Fix" &&
                    !document.isClosed &&
                    document.version === expectedVersion
                ) {
                    await openFix(document);
                }
            } else {
                const message =
                    isCleanPrediction(result.prediction) &&
                    diagnostics.length === 0
                        ? "Code looks good — no changes suggested"
                        : `${result.prediction} — no different fix was generated`;

                vscode.window.setStatusBarMessage(
                    `CodeGuardian: ${message}`,
                    5000
                );
            }
        } catch (error) {
            const message = error instanceof Error
                ? error.message
                : String(error);

            output.appendLine(
                `[Auto Review] Failed: ${message}`
            );

            if (
                !document.isClosed &&
                document.version === expectedVersion
            ) {
                vscode.window.setStatusBarMessage(
                    "CodeGuardian: Automatic review failed. " +
                    "Check that the backend is running.",
                    6000
                );
            }
        } finally {
            updateStatusBar();
        }
    }

    // Debounce edits so the API is called after five seconds of inactivity.
    const documentChangeListener =
        vscode.workspace.onDidChangeTextDocument(event => {
            const document = event.document;
            const key = uriKey(document);

            if (
                document.isClosed ||
                document.languageId === "plaintext" ||
                document.uri.scheme !== "file"
            ) {
                return;
            }

            const oldTimer = pendingTimers.get(key);

            if (oldTimer) {
                clearTimeout(oldTimer);
                pendingTimers.delete(key);
            }

            // Previous results are stale as soon as the user edits.
            latestFixes.delete(key);
            diagnosticCollection.delete(document.uri);

            const versionAtEdit = document.version;

            const timer = setTimeout(() => {
                pendingTimers.delete(key);
                updateStatusBar();

                void runAutomaticReview(
                    document,
                    versionAtEdit
                );
            }, DEBOUNCE_MS);

            pendingTimers.set(key, timer);
            updateStatusBar();
        });

    context.subscriptions.push(documentChangeListener);

    const activeEditorListener =
        vscode.window.onDidChangeActiveTextEditor(() => {
            updateStatusBar();
        });

    context.subscriptions.push(activeEditorListener);

    // Manual review command remains available.
    const reviewCommand = vscode.commands.registerCommand(
        "codeguardian.reviewCode",
        async () => {
            const editor = vscode.window.activeTextEditor;

            if (!editor) {
                vscode.window.showWarningMessage(
                    "CodeGuardian: Open a code file first."
                );
                return;
            }

            const document = editor.document;
            const selection = editor.selection;
            const isSelection = !selection.isEmpty;

            const reviewedRange = isSelection
                ? new vscode.Range(
                    selection.start,
                    selection.end
                )
                : new vscode.Range(
                    document.positionAt(0),
                    document.positionAt(document.getText().length)
                );

            const code = document.getText(reviewedRange);

            if (!code.trim()) {
                vscode.window.showWarningMessage(
                    "CodeGuardian: Select code or open a non-empty file."
                );
                return;
            }

            if (code.length > MAX_CODE_LENGTH) {
                vscode.window.showWarningMessage(
                    "CodeGuardian: Select a smaller code section " +
                    `(maximum ${MAX_CODE_LENGTH} characters).`
                );
                return;
            }

            const versionAtReview = document.version;

            try {
                await vscode.window.withProgress(
                    {
                        location:
                            vscode.ProgressLocation.Notification,
                        title:
                            "CodeGuardian is reviewing your code...",
                        cancellable: false
                    },
                    async () => {
                        const result = await requestReview(
                            document,
                            code
                        );

                        if (
                            document.isClosed ||
                            document.version !== versionAtReview ||
                            document.getText(reviewedRange) !== code
                        ) {
                            vscode.window.showWarningMessage(
                                "CodeGuardian: The reviewed code changed " +
                                "during analysis. Please review it again."
                            );
                            return;
                        }

                        const findings = getFindings(result);

                        const diagnostics = makeDiagnostics(
                            document,
                            findings,
                            reviewedRange.start.line,
                            reviewedRange.end.line
                        );

                        diagnosticCollection.set(
                            document.uri,
                            diagnostics
                        );

                        const toolsRun =
                            result.static_analysis?.tools_run ?? [];

                        const analysisAvailable =
                            result.analysis_available ??
                            result.static_analysis?.analysis_available ??
                            false;

                        const diagnosticSummary =
                            diagnostics.length > 0
                                ? `Displayed ${diagnostics.length} finding(s) in the editor and Problems panel.`
                                : analysisAvailable
                                    ? "Static analysis completed; no line-based findings were returned."
                                    : "No configured static analyzer was available for this language.";

                        const candidate = getCandidateCode(result);

                        const differentFix =
                            hasMeaningfulFix(code, candidate);

                        const choices = [
                            "View Details",
                            ...(differentFix
                                ? ["View Candidate Fix"]
                                : [])
                        ];

                        const choice =
                            await vscode.window.showInformationMessage(
                                `CodeGuardian: ${result.prediction} ` +
                                "(AI prediction — verify before trusting). " +
                                diagnosticSummary,
                                ...choices
                            );

                        if (choice === "View Details") {
                            const similarityText =
                                typeof result.similarity === "number"
                                    ? `${(
                                        result.similarity * 100
                                    ).toFixed(1)}%`
                                    : "Not available";

                            const details = [
                                `Language: ${result.language}`,
                                `Prediction: ${result.prediction}`,
                                `Raw prediction: ${result.raw_prediction}`,
                                "",
                                `Explanation: ${result.explanation}`,
                                "",
                                `Static analysis available: ${
                                    analysisAvailable ? "Yes" : "No"
                                }`,
                                `Tools run: ${
                                    toolsRun.length
                                        ? toolsRun.join(", ")
                                        : "None"
                                }`,
                                `Diagnostics displayed: ${diagnostics.length}`,
                                "",
                                "Findings:",
                                ...(findings.length
                                    ? findings.map(finding =>
                                        `Line ${finding.line ?? "unknown"} | ` +
                                        `${finding.severity} | ` +
                                        `${finding.tool}` +
                                        `${
                                            finding.rule
                                                ? ` (${finding.rule})`
                                                : ""
                                        }: ${finding.message}`
                                    )
                                    : ["No findings returned."]),
                                "",
                                `Matched issue: ${
                                    result.matched_issue_type ??
                                    "Not specified"
                                }`,
                                `Matched label: ${
                                    result.matched_label ??
                                    "Not specified"
                                }`,
                                `Similarity: ${similarityText}`,
                                `Fix source: ${
                                    result.fix_source ?? "Not specified"
                                }`,
                                `Fix syntax validation: ${
                                    result.fix_syntax_message ??
                                    "Not available"
                                }`,
                                `Syntax valid: ${
                                    result.fix_syntax_valid === true
                                        ? "Yes"
                                        : result.fix_syntax_valid === false
                                            ? "No"
                                            : "Not checked"
                                }`,
                                "",
                                `Fix explanation: ${
                                    result.fix_explanation ??
                                    "No explanation available."
                                }`,
                                `Repair error: ${
                                    result.repair_error ?? "None"
                                }`,
                                "",
                                `Warning: ${result.warning ?? "None"}`,
                                "",
                                "Note: Syntax validation and static analysis " +
                                "do not prove that code is correct or secure."
                            ].join("\n");

                            const detailsDocument =
                                await vscode.workspace.openTextDocument({
                                    content: details,
                                    language: "plaintext"
                                });

                            await vscode.window.showTextDocument(
                                detailsDocument,
                                { preview: true }
                            );

                            return;
                        }

                        if (
                            choice !== "View Candidate Fix" ||
                            !candidate ||
                            !differentFix
                        ) {
                            return;
                        }

                        const actions = isSelection
                            ? ["View Fix", "Apply Fix"]
                            : ["View Fix"];

                        const action =
                            await vscode.window.showInformationMessage(
                                `Fix source: ${
                                    result.fix_source ?? "Not specified"
                                }. ` +
                                `Syntax check: ${
                                    result.fix_syntax_valid === true
                                        ? "Passed"
                                        : result.fix_syntax_valid === false
                                            ? "Failed"
                                            : "Not available"
                                }. Review and test the candidate before using it.`,
                                ...actions
                            );

                        if (action === "View Fix") {
                            const fixDocument =
                                await vscode.workspace.openTextDocument({
                                    content: candidate,
                                    language: document.languageId
                                });

                            await vscode.window.showTextDocument(
                                fixDocument,
                                { preview: true }
                            );

                            return;
                        }

                        if (action !== "Apply Fix" || !isSelection) {
                            return;
                        }

                        const activeEditor =
                            vscode.window.activeTextEditor;

                        if (
                            !activeEditor ||
                            activeEditor.document.uri.toString() !==
                                document.uri.toString() ||
                            document.isClosed ||
                            document.getText(reviewedRange) !== code
                        ) {
                            vscode.window.showWarningMessage(
                                "CodeGuardian: The reviewed code has changed. " +
                                "Run the review again before applying a fix."
                            );
                            return;
                        }

                        const originalLines =
                            code.trim().split(/\r?\n/).length;

                        const candidateLines =
                            candidate.trim().split(/\r?\n/).length;

                        if (
                            originalLines >= 8 &&
                            candidateLines < originalLines * 0.5
                        ) {
                            vscode.window.showWarningMessage(
                                "CodeGuardian blocked this fix because the " +
                                "candidate is much shorter than the selected code. " +
                                "Review it manually."
                            );
                            return;
                        }

                        if (result.fix_syntax_valid === false) {
                            const proceed =
                                await vscode.window.showWarningMessage(
                                    "The candidate failed syntax validation. " +
                                    "Apply it anyway?",
                                    { modal: true },
                                    "Apply Anyway"
                                );

                            if (proceed !== "Apply Anyway") {
                                return;
                            }
                        }

                        const confirmation =
                            await vscode.window.showWarningMessage(
                                "Replace only the selected code with this " +
                                "candidate fix? Review the candidate first.",
                                { modal: true },
                                "Apply Fix"
                            );

                        if (confirmation !== "Apply Fix") {
                            return;
                        }

                        if (
                            document.isClosed ||
                            document.getText(reviewedRange) !== code
                        ) {
                            vscode.window.showWarningMessage(
                                "CodeGuardian: The source changed before the " +
                                "fix could be applied. Review it again."
                            );
                            return;
                        }

                        const applied = await activeEditor.edit(
                            editBuilder => {
                                editBuilder.replace(
                                    reviewedRange,
                                    candidate
                                );
                            }
                        );

                        if (applied) {
                            diagnosticCollection.delete(
                                document.uri
                            );

                            latestFixes.delete(uriKey(document));
                            updateStatusBar();

                            vscode.window.showInformationMessage(
                                "CodeGuardian: Candidate fix applied. " +
                                "Run the review again and test the code."
                            );
                        } else {
                            vscode.window.showErrorMessage(
                                "CodeGuardian: Could not apply the candidate fix."
                            );
                        }
                    }
                );
            } catch (error) {
                const message = error instanceof Error
                    ? error.message
                    : String(error);

                vscode.window.showErrorMessage(
                    "CodeGuardian could not review the code. " +
                    `Check that the backend is running. ${message}`
                );
            }
        }
    );

    context.subscriptions.push(reviewCommand);

    context.subscriptions.push({
        dispose: () => {
            for (const timer of pendingTimers.values()) {
                clearTimeout(timer);
            }

            pendingTimers.clear();
            latestFixes.clear();
        }
    });

    output.appendLine(
        "CodeGuardian activated. Automatic review waits five seconds after editing."
    );
}

export function deactivate() {}