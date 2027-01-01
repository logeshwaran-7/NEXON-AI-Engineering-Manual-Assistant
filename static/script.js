
document.addEventListener("DOMContentLoaded", () => {

    // =========================================
    // 1. HTML ELEMENTS
    // =========================================

    const uploadForm = document.getElementById("uploadForm");
    const fileInput = document.getElementById("pdfFile");
    const uploadButton = document.getElementById("uploadButton");
    const uploadStatus = document.getElementById("uploadStatus");

    const chatForm = document.getElementById("questionForm");
    const questionInput = document.getElementById("questionInput");
    const chatBox = document.getElementById("chatBox");
    const askButton = document.getElementById("askButton");

    const conflictButton = document.getElementById("detectConflictButton");
    const conflictResult = document.getElementById("conflictResult");

    let latestConflictAnalysis = "";
    let latestConflictSources = [];

    // =========================================
    // 2. HELPER FUNCTIONS
    // =========================================

    function setLoading(button, loading, normalText, loadingText) {
        if (!button) return;

        button.disabled = loading;
        button.textContent = loading ? loadingText : normalText;
    }

    function addChatMessage(type, message) {
        if (!chatBox) return;

        const messageDiv = document.createElement("div");
        messageDiv.className = `message ${type}-message`;

        const avatar = document.createElement("div");
        avatar.className = "message-avatar";
        avatar.textContent = type === "user" ? "U" : "N";

        const content = document.createElement("div");
        content.className = "message-content";

        const heading = document.createElement("strong");
        heading.textContent =
            type === "user" ? "You" : "NEXON AI Assistant";

        const paragraph = document.createElement("p");
        paragraph.textContent = message;

        content.appendChild(heading);
        content.appendChild(paragraph);

        messageDiv.appendChild(avatar);
        messageDiv.appendChild(content);

        chatBox.appendChild(messageDiv);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    function getUniqueSources(sources) {
        if (!Array.isArray(sources)) return [];

        const unique = [];
        const seen = new Set();

        sources.forEach(source => {
            const filename =
                source.filename || source.document || "Unknown PDF";

            const page = source.page ?? "Unknown";
            const key = `${filename.toLowerCase()}-${page}`;

            if (!seen.has(key)) {
                seen.add(key);
                unique.push({ filename, page });
            }
        });

        return unique;
    }

    function displaySources(container, sources) {
        const uniqueSources = getUniqueSources(sources);

        if (!container || uniqueSources.length === 0) return;

        const heading = document.createElement("h4");
        heading.textContent = "Document References";

        const list = document.createElement("ul");
        list.className = "source-list";

        uniqueSources.forEach(source => {
            const item = document.createElement("li");
            item.textContent =
                `${source.filename} — Page ${source.page}`;

            list.appendChild(item);
        });

        container.appendChild(heading);
        container.appendChild(list);
    }

    function removeRfiPanel() {
        document.getElementById("rfiPanel")?.remove();
        document.getElementById("generateRfiButton")?.remove();
    }

    // =========================================
    // 3. PDF UPLOAD AND PROCESSING
    // =========================================

    if (!uploadForm) {
        console.error("Upload form not found. Check uploadForm ID.");
    } else {

        uploadForm.addEventListener("submit", async event => {

            event.preventDefault();

            console.log("PDF upload started.");

            if (!fileInput || !fileInput.files.length) {
                uploadStatus.textContent =
                    "Please select a PDF file first.";

                uploadStatus.className = "status-message error";
                return;
            }

            const file = fileInput.files[0];

            if (!file.name.toLowerCase().endsWith(".pdf")) {
                uploadStatus.textContent =
                    "Please select a valid PDF file.";

                uploadStatus.className = "status-message error";
                return;
            }

            const formData = new FormData();
            formData.append("file", file);

            setLoading(
                uploadButton,
                true,
                "Upload & Process PDF",
                "Processing PDF..."
            );

            uploadStatus.textContent =
                "Uploading and processing your engineering manual. Please wait...";

            uploadStatus.className = "status-message info";

            try {

                const response = await fetch("/upload", {
                    method: "POST",
                    body: formData
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(
                        result.error || "PDF processing failed."
                    );
                }

                uploadStatus.textContent =
                    result.message || "PDF uploaded and processed successfully!";

                uploadStatus.className = "status-message success";

                // Reset previous analysis because a new manual was uploaded.
                latestConflictAnalysis = "";
                latestConflictSources = [];

                if (conflictResult) {
                    conflictResult.innerHTML =
                        "<p>PDF uploaded. Click Scan for Engineering Conflicts to analyse it.</p>";
                }

                removeRfiPanel();

                // Keep the selected filename visible after upload.
                console.log("PDF uploaded successfully:", file.name);

            } catch (error) {

                console.error("PDF upload error:", error);

                uploadStatus.textContent =
                    "Upload failed: " + error.message;

                uploadStatus.className = "status-message error";

            } finally {

                setLoading(
                    uploadButton,
                    false,
                    "Upload & Process PDF",
                    "Processing PDF..."
                );

            }
        });
    }

    // =========================================
    // 4. AI QUESTION AND ANSWER
    // =========================================

    if (chatForm) {

        chatForm.addEventListener("submit", async event => {

            event.preventDefault();

            const question = questionInput.value.trim();

            if (!question) return;

            addChatMessage("user", question);

            questionInput.value = "";

            setLoading(
                askButton,
                true,
                "Ask AI →",
                "Thinking..."
            );

            const loading = document.createElement("div");
            loading.className = "message assistant-message";

            const loadingText = document.createElement("p");
            loadingText.textContent =
                "NEXON AI is analysing your engineering manual...";

            loading.appendChild(loadingText);
            chatBox.appendChild(loading);

            try {

                const response = await fetch("/ask", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ question })
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(
                        result.error || "Question processing failed."
                    );
                }

                loading.remove();

                addChatMessage(
                    "assistant",
                    result.answer || "No answer returned."
                );

                if (result.sources?.length) {

                    const sourceContainer =
                        document.createElement("div");

                    sourceContainer.className =
                        "message assistant-message";

                    displaySources(
                        sourceContainer,
                        result.sources
                    );

                    chatBox.appendChild(sourceContainer);
                }

            } catch (error) {

                loading.remove();

                console.error("AI question error:", error);

                addChatMessage(
                    "assistant",
                    "Error: " + error.message
                );

            } finally {

                setLoading(
                    askButton,
                    false,
                    "Ask AI →",
                    "Thinking..."
                );

                questionInput.focus();
            }
        });
    }

    // =========================================
    // 5. ENGINEERING CONFLICT DETECTOR
    // =========================================

    if (conflictButton) {

        conflictButton.addEventListener("click", async event => {

            // Prevent accidental form submission or page navigation.
            event.preventDefault();

            removeRfiPanel();

            latestConflictAnalysis = "";
            latestConflictSources = [];

            conflictResult.innerHTML =
                "<p>Scanning uploaded engineering manuals. Please wait...</p>";

            setLoading(
                conflictButton,
                true,
                "Scan for Engineering Conflicts",
                "Scanning..."
            );

            const conflictQuestion = `
Analyse the uploaded engineering manuals for conflicting technical requirements.

Compare original engineering requirements concerning:
- Structural steel grades
- Member dimensions
- Frame spacing
- Roof specifications
- Bolt and connection requirements
- Material specifications
- Coating requirements
- Inspection and quality requirements

IMPORTANT:
1. Identify only genuine differences concerning the same property or component.
2. Use exact quotations from the original PDF.
3. Give the PDF filename and page number for each requirement.
4. Do not treat test instructions, examples, or explanatory notes as independent requirements.
5. Do not invent missing information.
6. Do not decide which requirement takes priority.
7. Recommend human engineering verification or an RFI.

Use a clear structure:

ENGINEERING CONFLICT ANALYSIS

Conflict:
Requirement 1:
PDF:
Page:
Exact quotation:

Requirement 2:
PDF:
Page:
Exact quotation:

Why this may be a conflict:

Recommended action:

If no direct conflicts are identified, clearly state that.
            `.trim();

            try {

                const response = await fetch("/ask", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        question: conflictQuestion
                    })
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(
                        result.error || "Conflict analysis failed."
                    );
                }

                latestConflictAnalysis =
                    result.answer || "No conflict analysis returned.";

                latestConflictSources =
                    Array.isArray(result.sources)
                        ? result.sources
                        : [];

                displayConflictResults();

            } catch (error) {

                console.error("Conflict detector error:", error);

                conflictResult.innerHTML = "";

                const errorParagraph = document.createElement("p");
                errorParagraph.className = "error-message";
                errorParagraph.textContent =
                    "Unable to complete conflict analysis: " +
                    error.message;

                conflictResult.appendChild(errorParagraph);

            } finally {

                setLoading(
                    conflictButton,
                    false,
                    "Scan for Engineering Conflicts",
                    "Scanning..."
                );

            }
        });
    }

    // =========================================
    // 6. DISPLAY CONFLICT RESULTS
    // =========================================

    function displayConflictResults() {

        conflictResult.innerHTML = "";

        const heading = document.createElement("h3");
        heading.textContent = "Conflict Analysis Results";

        const answer = document.createElement("div");
        answer.className = "conflict-answer";
        answer.textContent = latestConflictAnalysis;

        conflictResult.appendChild(heading);
        conflictResult.appendChild(answer);

        const sourceContainer = document.createElement("div");
        sourceContainer.className = "conflict-sources";

        displaySources(
            sourceContainer,
            latestConflictSources
        );

        conflictResult.appendChild(sourceContainer);

        const notice = document.createElement("p");
        notice.className = "rfi-notice";

        notice.textContent =
            "AI-generated findings must be reviewed by a qualified engineer before any procurement, fabrication, or construction decision.";

        conflictResult.appendChild(notice);

        const rfiButton = document.createElement("button");

        rfiButton.id = "generateRfiButton";
        rfiButton.type = "button";
        rfiButton.className = "primary-button";
        rfiButton.textContent = "Generate RFI Draft";

        rfiButton.addEventListener(
            "click",
            generateRfiDraft
        );

        conflictResult.appendChild(rfiButton);
    }

    // =========================================
    // 7. RFI GENERATOR
    // =========================================

    function generateRfiDraft() {

        if (!latestConflictAnalysis) {
            alert("Please scan for conflicts first.");
            return;
        }

        removeRfiPanel();

        const today = new Date().toLocaleDateString("en-IN");

        const sourceLines = getUniqueSources(
            latestConflictSources
        ).map(source =>
            `- ${source.filename}, Page ${source.page}`
        );

        const rfiText = `
REQUEST FOR INFORMATION (RFI)

Project: Engineering Manual Review
RFI Reference: NEXON-AI-RFI-001
Date: ${today}

Subject: Clarification Required – Potentially Conflicting Engineering Requirements

1. BACKGROUND

During the review of the uploaded engineering documentation, the AI-assisted document review system identified potentially conflicting or unclear technical requirements.

2. IDENTIFIED ISSUE

${latestConflictAnalysis}

3. SUPPORTING DOCUMENT REFERENCES

${sourceLines.length
    ? sourceLines.join("\n")
    : "No document references available."}

4. CLARIFICATION REQUIRED

Kindly review the identified requirements and confirm:

1. Which requirement is the intended and approved requirement?
2. Is a revised or consolidated engineering document available?
3. Should the relevant drawings and specifications be updated?
4. Are any additional instructions required before proceeding?

5. RESPONSE REQUESTED

Please provide written clarification and confirm the applicable engineering requirement.

6. IMPORTANT NOTE

This RFI is an AI-generated draft. All technical information and references must be verified by the responsible engineering team before formal submission.

Prepared by:
NEXON AI – Smart Engineering Manual Assistant

Status: Draft – Pending Human Engineering Review
        `.trim();

        displayRfiDraft(rfiText);
    }

    // =========================================
    // 8. DISPLAY RFI DRAFT
    // =========================================

    function displayRfiDraft(draft) {

        const panel = document.createElement("section");

        panel.id = "rfiPanel";
        panel.className = "rfi-card";

        const heading = document.createElement("h3");
        heading.textContent = "Generated RFI Draft";

        const description = document.createElement("p");
        description.textContent =
            "Review and edit this RFI before formal submission.";

        const editor = document.createElement("textarea");

        editor.className = "rfi-editor";
        editor.value = draft;

        const actions = document.createElement("div");
        actions.className = "rfi-actions";

        const copyButton = document.createElement("button");

        copyButton.type = "button";
        copyButton.textContent = "Copy RFI";

        copyButton.addEventListener("click", async () => {

            try {

                await navigator.clipboard.writeText(editor.value);

                copyButton.textContent = "Copied!";

                setTimeout(() => {
                    copyButton.textContent = "Copy RFI";
                }, 2000);

            } catch (error) {

                console.error("Clipboard error:", error);

                editor.focus();
                editor.select();

                alert("Select and copy the RFI text manually.");
            }
        });

        const downloadButton = document.createElement("button");

        downloadButton.type = "button";
        downloadButton.className = "rfi-download-button";
        downloadButton.textContent = "Download RFI";

        downloadButton.addEventListener("click", () => {

            const blob = new Blob(
                [editor.value],
                { type: "text/plain;charset=utf-8" }
            );

            const url = URL.createObjectURL(blob);

            const link = document.createElement("a");

            link.href = url;
            link.download = "NEXON_AI_RFI_Draft.txt";

            document.body.appendChild(link);
            link.click();
            link.remove();

            URL.revokeObjectURL(url);
        });

        actions.appendChild(copyButton);
        actions.appendChild(downloadButton);

        panel.appendChild(heading);
        panel.appendChild(description);
        panel.appendChild(editor);
        panel.appendChild(actions);

        conflictResult.appendChild(panel);

        panel.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
    }

});
