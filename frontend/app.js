const state = {
  mode: "text",
  filePayload: null,
  fileType: null,
  fileName: null,
};

const API_BASE_URL = window.DOC_API_BASE_URL || "http://127.0.0.1:8002";

const elements = {
  modeButtons: Array.from(document.querySelectorAll(".mode-button")),
  textMode: document.getElementById("textMode"),
  fileMode: document.getElementById("fileMode"),
  documentText: document.getElementById("documentText"),
  documentFile: document.getElementById("documentFile"),
  filePreview: document.getElementById("filePreview"),
  analyzerStrategy: document.getElementById("analyzerStrategy"),
  searchKeyword: document.getElementById("searchKeyword"),
  processButton: document.getElementById("processButton"),
  sampleButton: document.getElementById("sampleButton"),
  clearButton: document.getElementById("clearButton"),
  statusMessage: document.getElementById("statusMessage"),
  intentBadge: document.getElementById("intentBadge"),
  confidenceLabel: document.getElementById("confidenceLabel"),
  rationaleText: document.getElementById("rationaleText"),
  responseText: document.getElementById("responseText"),
  summaryText: document.getElementById("summaryText"),
  vectorStoreBadge: document.getElementById("vectorStoreBadge"),
  entityGrid: document.getElementById("entityGrid"),
  signalList: document.getElementById("signalList"),
  keywordList: document.getElementById("keywordList"),
  semanticList: document.getElementById("semanticList"),
  parsedOutput: document.getElementById("parsedOutput"),
};

const patterns = {
  email: /\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b/g,
  isoDate: /\b\d{4}-\d{2}-\d{2}\b/g,
  money: /\$\d+(?:,\d{3})*(?:\.\d{2})?\b/g,
  invoiceTerms: /\b(invoice|payment|amount due|bill|balance due)\b/i,
  supportTerms: /\b(help|issue|error|support|problem|failed|unable)\b/i,
  scheduleTerms: /\b(meeting|schedule|appointment|calendar|reschedule)\b/i,
};

function setMode(mode) {
  state.mode = mode;
  elements.modeButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.mode === mode);
  });
  elements.textMode.classList.toggle("hidden", mode !== "text");
  elements.fileMode.classList.toggle("hidden", mode !== "file");
  elements.statusMessage.textContent =
    mode === "text"
      ? "Text mode selected. Paste a document and run the pipeline."
      : "File mode selected. Upload a .txt or .json file and run the pipeline.";
}

function collectMatches(text, regex) {
  return [...new Set(text.match(regex) || [])];
}

function parseTextDocument(text) {
  return {
    text: text.trim(),
    metadata: {
      source_type: "text",
    },
  };
}

function parseJsonDocument(jsonValue) {
  const objectValue = typeof jsonValue === "string" ? JSON.parse(jsonValue) : jsonValue;
  const text = [objectValue.title, objectValue.body, objectValue.notes]
    .filter(Boolean)
    .join("\n");
  return {
    text: text.trim(),
    metadata: {
      source_type: "json",
      fields: Object.keys(objectValue).sort(),
    },
  };
}

function analyzeWithKeywordEntity(document) {
  const text = document.text;
  const lower = text.toLowerCase();

  return {
    entities: {
      emails: collectMatches(text, patterns.email),
      dates: collectMatches(text, patterns.isoDate),
      amounts: collectMatches(text, patterns.money),
    },
    signals: {
      has_invoice_terms: patterns.invoiceTerms.test(lower),
      has_support_terms: patterns.supportTerms.test(lower),
      has_schedule_terms: patterns.scheduleTerms.test(lower),
      word_count: text ? text.split(/\s+/).length : 0,
    },
  };
}

function analyzeWithHeuristicSummary(document) {
  const words = document.text.split(/\s+/).filter(Boolean);
  const counts = {};

  words.forEach((word) => {
    const normalized = word.toLowerCase().replace(/[^a-z0-9]/g, "");
    if (normalized.length < 4) {
      return;
    }
    counts[normalized] = (counts[normalized] || 0) + 1;
  });

  const ranked = Object.entries(counts)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 5);

  return {
    entities: {
      keywords: ranked.map(([word]) => word),
    },
    signals: {
      summary_keywords: ranked,
      word_count: words.length,
    },
  };
}

function decideIntent(document, analysis) {
  const { entities, signals } = analysis;

  if (!document.text.trim()) {
    return {
      intent: "empty",
      confidence: 1,
      rationale: "Input document is empty.",
    };
  }

  if (signals.has_invoice_terms || (entities.amounts && entities.amounts.length)) {
    return {
      intent: "invoice",
      confidence: 0.94,
      rationale: "Detected invoice language or explicit payment amounts.",
    };
  }

  if (signals.has_support_terms) {
    return {
      intent: "support",
      confidence: 0.9,
      rationale: "Detected troubleshooting or support-oriented phrases.",
    };
  }

  if (signals.has_schedule_terms || (entities.dates && entities.dates.length)) {
    return {
      intent: "scheduling",
      confidence: 0.88,
      rationale: "Detected date-driven or scheduling-related language.",
    };
  }

  return {
    intent: "general",
    confidence: 0.7,
    rationale: "No dominant specialized pattern matched, so the document was treated as general content.",
  };
}

function generateResponse(document, analysis, decision) {
  if (decision.intent === "invoice") {
    const amounts = (analysis.entities.amounts || []).join(", ") || "no explicit amount";
    return `Invoice document detected. Extracted amounts: ${amounts}. Suggested next step: route to billing review.`;
  }

  if (decision.intent === "support") {
    const emails = (analysis.entities.emails || []).join(", ") || "no sender email found";
    return `Support-style request detected. Contact signals: ${emails}. Suggested next step: create a support case.`;
  }

  if (decision.intent === "scheduling") {
    const dates = (analysis.entities.dates || []).join(", ") || "no explicit date found";
    return `Scheduling-related content detected. Mentioned dates: ${dates}. Suggested next step: send to calendar workflow.`;
  }

  if (decision.intent === "empty") {
    return "The submitted document is empty, so no action was taken.";
  }

  return `General document detected. Preview: ${document.text.split(/\s+/).slice(0, 20).join(" ")}`;
}

function renderEntities(entities) {
  const entries = Object.entries(entities);
  elements.entityGrid.innerHTML = "";

  if (!entries.length) {
    elements.entityGrid.innerHTML = "<p>No entity output available yet.</p>";
    return;
  }

  entries.forEach(([name, values]) => {
    const card = document.createElement("section");
    card.className = "entity-card";
    const items = Array.isArray(values) ? values : [JSON.stringify(values)];
    card.innerHTML = `
      <h3>${name.replace(/_/g, " ")}</h3>
      <ul class="entity-list">
        ${items.length ? items.map((value) => `<li>${escapeHtml(String(value))}</li>`).join("") : "<li>None</li>"}
      </ul>
    `;
    elements.entityGrid.appendChild(card);
  });
}

function renderSignals(signals) {
  const entries = Object.entries(signals);
  elements.signalList.innerHTML = entries.length
    ? entries
        .map(([name, value]) => `<li><strong>${escapeHtml(name.replace(/_/g, " "))}:</strong> ${escapeHtml(formatValue(value))}</li>`)
        .join("")
    : "<li>No signals available yet.</li>";
}

function renderSemanticMatches(matches) {
  if (!matches.length) {
    elements.semanticList.innerHTML = "<li>No semantic matches returned yet.</li>";
    return;
  }

  elements.semanticList.innerHTML = matches
    .map((match) => {
      const labelParts = [
        match.file_name || match.source_type || "document",
        match.intent ? `intent: ${match.intent}` : null,
        Number.isFinite(match.score) ? `score: ${match.score.toFixed(3)}` : null,
      ].filter(Boolean);

      return `
        <li class="semantic-item">
          <strong>${escapeHtml(labelParts.join(" | "))}</strong>
          <p>${escapeHtml(match.text || "No excerpt returned.")}</p>
        </li>
      `;
    })
    .join("");
}

function renderKeywordMatches(matches, keyword) {
  if (!matches.length) {
    const label = keyword ? `No matches found for "${keyword}".` : "No keyword search has been run yet.";
    elements.keywordList.innerHTML = `<li>${escapeHtml(label)}</li>`;
    return;
  }

  elements.keywordList.innerHTML = matches
    .map((match) => {
      return `
        <li class="keyword-item">
          <strong>${escapeHtml(match.keyword || keyword || "keyword")}</strong>
          <p>${escapeHtml(match.snippet || "")}</p>
          <span class="keyword-range">Start: ${escapeHtml(String(match.start))} | End: ${escapeHtml(String(match.end))}</span>
        </li>
      `;
    })
    .join("");
}

function formatValue(value) {
  if (Array.isArray(value)) {
    return value.map((item) => (Array.isArray(item) ? item.join(": ") : item)).join(", ");
  }
  if (typeof value === "object" && value !== null) {
    return JSON.stringify(value);
  }
  return String(value);
}

function renderResult(document, analysis, decision, response, aiSummary, vectorStore, semanticMatches, keywordMatches, keyword) {
  elements.intentBadge.textContent = decision.intent;
  elements.intentBadge.dataset.intent = decision.intent;
  elements.confidenceLabel.textContent = `Confidence: ${(decision.confidence * 100).toFixed(0)}%`;
  elements.rationaleText.textContent = decision.rationale;
  elements.responseText.textContent = response;
  elements.summaryText.textContent = aiSummary || "No AI summary returned yet.";
  elements.vectorStoreBadge.textContent = `Vector store: ${vectorStore || "local"}`;
  elements.parsedOutput.textContent = JSON.stringify(document, null, 2);
  renderEntities(analysis.entities);
  renderSignals(analysis.signals);
  renderSemanticMatches(semanticMatches);
  renderKeywordMatches(keywordMatches, keyword);
}

function renderBackendResult(result) {
  const parsedDocument = result.parsed_document || { text: "", metadata: {} };
  const analysis = result.analysis || { entities: {}, signals: {} };
  const decision = result.decision || {
    intent: "general",
    confidence: 0,
    rationale: "No decision returned.",
  };
  const response = result.response || "";
  const aiSummary = result.ai_summary || "";
  const vectorStore = result.vector_store || "local";
  const semanticMatches = Array.isArray(result.semantic_matches) ? result.semantic_matches : [];
  const keywordMatches = Array.isArray(result.keyword_matches) ? result.keyword_matches : [];
  const keyword = result.keyword || elements.searchKeyword.value.trim();

  renderResult(
    parsedDocument,
    analysis,
    decision,
    response,
    aiSummary,
    vectorStore,
    semanticMatches,
    keywordMatches,
    keyword,
  );
  elements.statusMessage.textContent = result.cache_hit
    ? "Pipeline completed successfully. Cache hit."
    : "Pipeline completed successfully.";
}

async function processDocument() {
  try {
    const analyzerStrategy = elements.analyzerStrategy.value;
    const searchKeyword = elements.searchKeyword.value.trim();
    let payload;

    if (state.mode === "text") {
      payload = {
        mode: "text",
        analyzer_strategy: analyzerStrategy,
        search_keyword: searchKeyword,
        text: elements.documentText.value,
      };
    } else {
      if (!state.filePayload) {
        throw new Error("Choose a file before processing.");
      }

      payload = {
        mode: "file",
        analyzer_strategy: analyzerStrategy,
        search_keyword: searchKeyword,
        file_type: state.fileType,
        file_name: state.fileName,
      };

      if (state.fileType === "json") {
        payload.json_payload = state.filePayload;
      } else {
        payload.text = String(state.filePayload);
      }
    }

    elements.statusMessage.textContent = "Sending document to backend...";

    const response = await fetch(`${API_BASE_URL}/process`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.detail || "Backend request failed.");
    }

    renderBackendResult(result);
  } catch (error) {
    const endpoint = `${API_BASE_URL}/process`;
    elements.statusMessage.textContent = `${error.message} Check that the backend is running at ${endpoint}.`;
  }
}

function loadSample() {
  setMode("text");
  elements.documentText.value =
    "Invoice 42 is due on 2026-05-10. Amount due: $1,250.00. If you have questions, email billing@example.com.";
  elements.analyzerStrategy.value = "keyword_entity";
  elements.statusMessage.textContent = "Sample invoice loaded. Run the pipeline to inspect the output.";
}

function clearWorkspace() {
  elements.documentText.value = "";
  elements.documentFile.value = "";
  elements.filePreview.textContent = "No file selected yet.";
  state.filePayload = null;
  state.fileType = null;
  state.fileName = null;
  elements.intentBadge.textContent = "Awaiting input";
  delete elements.intentBadge.dataset.intent;
  elements.confidenceLabel.textContent = "Confidence: --";
  elements.rationaleText.textContent = "The decision engine rationale will appear here.";
  elements.responseText.textContent = "The generated response will appear here.";
  elements.summaryText.textContent = "The OpenAI summary will appear here.";
  elements.vectorStoreBadge.textContent = "Vector store: local";
  elements.entityGrid.innerHTML = "";
  elements.signalList.innerHTML = "";
  elements.keywordList.innerHTML = "<li>No keyword search has been run yet.</li>";
  elements.semanticList.innerHTML = "";
  elements.parsedOutput.textContent = "No parsed document yet.";
  elements.statusMessage.textContent = "Workspace cleared.";
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function handleFileSelection(event) {
  const file = event.target.files[0];
  if (!file) {
    return;
  }

  const extension = file.name.split(".").pop().toLowerCase();
  if (!["txt", "json"].includes(extension)) {
    elements.statusMessage.textContent = "Only .txt and .json files are supported.";
    event.target.value = "";
    return;
  }

  const content = await file.text();
  state.filePayload = extension === "json" ? JSON.parse(content) : content;
  state.fileType = extension;
  state.fileName = file.name;
  elements.filePreview.textContent = content.slice(0, 1200) || "Selected file is empty.";
  elements.statusMessage.textContent = `${file.name} loaded and ready for analysis.`;
}

elements.modeButtons.forEach((button) => {
  button.addEventListener("click", () => setMode(button.dataset.mode));
});

elements.processButton.addEventListener("click", processDocument);
elements.sampleButton.addEventListener("click", loadSample);
elements.clearButton.addEventListener("click", clearWorkspace);
elements.documentFile.addEventListener("change", handleFileSelection);

renderEntities({});
renderSignals({});
renderKeywordMatches([], "");
renderSemanticMatches([]);
