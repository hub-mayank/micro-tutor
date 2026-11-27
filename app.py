"""
Personal Tutor - Handcrafted Minimalist AI Knowledge Tool
=========================================================
A self-contained Python micro-tutor designed for basic & intermediate questions.
- Answers in 1-5 words or structured JSON.
- Server-side API key configuration (Zero client-side leakage).
- Authentic, human-crafted editorial UI (No generic purple AI gradients or glassmorphism).
- Intelligent fallback cascade (gemini-3.8-flash -> gemini-3.5-flash -> gemini-flash-latest).
- Zero external dependencies (Python standard library only).
"""

import http.server
import json
import os
import sys
import urllib.request
import urllib.error
import webbrowser

# ==============================================================================
# 🔑 API KEY & MODEL CONFIGURATION (Server-Side Only - Never exposed to client)
# ==============================================================================
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip() or "YOUR_GEMINI_API_KEY_HERE"

PRIMARY_MODEL = "gemini-3.8-flash"
FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-flash-latest"]
PORT = 8000

# ==============================================================================
# PROMPT DEFINITIONS (Strict brevity constraints)
# ==============================================================================
SYSTEM_INSTRUCTION_CONCISE = (
    "You are an authoritative, ultra-concise reference tutor. "
    "Rules:\n"
    "1. Answer basic and intermediate questions directly in 1 to 5 words maximum.\n"
    "2. Never use conversational filler, pleasantries, or introductory phrases.\n"
    "3. Output only the factual answer."
)

SYSTEM_INSTRUCTION_JSON = (
    "You are an ultra-concise structured data tutor. "
    "Rules:\n"
    "1. Return ONLY a valid JSON object matching this exact schema:\n"
    "   {\n"
    "     \"query\": \"<shortened query or topic>\",\n"
    "     \"answer\": \"<direct answer in at most 6 words>\",\n"
    "     \"domain\": \"<subject or field>\"\n"
    "   }\n"
    "2. Never include markdown code fences or explanatory text outside the JSON."
)


# ==============================================================================
# GEMINI API BACKEND CALL WITH AUTO-FALLBACK & RESILIENCE
# ==============================================================================
def execute_gemini_request(model_name: str, api_key: str, question: str, is_json: bool) -> tuple[bool, dict | str, str]:
    """
    Executes a single API request against a specific model.
    Returns: (success: bool, result_or_error: dict|str, actual_model: str)
    """
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    sys_instruction = SYSTEM_INSTRUCTION_JSON if is_json else SYSTEM_INSTRUCTION_CONCISE

    payload = {
        "systemInstruction": {
            "parts": [{"text": sys_instruction}]
        },
        "contents": [
            {
                "parts": [{"text": question}]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            # Adequate tokens so reasoning models (thinking tokens) don't starve candidate output
            "maxOutputTokens": 800
        }
    }

    if is_json:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    json_data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=json_data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        response_body = response.read().decode("utf-8")
        data = json.loads(response_body)

        candidates = data.get("candidates", [])
        if not candidates:
            return False, "No candidates returned by model.", model_name

        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        if not parts:
            return False, "Empty content returned.", model_name

        text = parts[0].get("text", "").strip()

        if is_json:
            cleaned = text
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            try:
                parsed = json.loads(cleaned)
                return True, parsed, model_name
            except json.JSONDecodeError:
                return True, cleaned, model_name
        else:
            return True, text, model_name


def query_gemini(question: str, output_format: str = "concise") -> dict:
    """
    Sends question to Gemini API with automatic model fallback for 503/429 spikes.
    """
    api_key = GEMINI_API_KEY.strip()
    if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
        return {
            "success": False,
            "error": "Gemini API key is not configured. Please set GEMINI_API_KEY in app.py."
        }

    question = question.strip()
    if not question:
        return {
            "success": False,
            "error": "Please enter a question to ask."
        }

    is_json = (output_format.lower() == "json")
    models_to_try = [PRIMARY_MODEL] + [m for m in FALLBACK_MODELS if m != PRIMARY_MODEL]

    last_error = ""
    for model in models_to_try:
        try:
            success, result, used_model = execute_gemini_request(model, api_key, question, is_json)
            if success:
                return {
                    "success": True,
                    "format": "json" if is_json and isinstance(result, dict) else "text",
                    "data": result,
                    "model": used_model
                }
            else:
                last_error = str(result)
        except urllib.error.HTTPError as e:
            err_msg = f"HTTP Error {e.code}"
            try:
                err_body = json.loads(e.read().decode("utf-8"))
                if "error" in err_body and "message" in err_body["error"]:
                    err_msg = err_body["error"]["message"]
            except Exception:
                pass
            last_error = err_msg
            # If 503 (high demand) or 429 (rate limit) or 404, try next fallback model
            if e.code in [503, 429, 404]:
                continue
            else:
                # Other HTTP errors (e.g., 400 or 403 invalid key) shouldn't cycle through models
                return {"success": False, "error": err_msg}
        except urllib.error.URLError as e:
            return {"success": False, "error": f"Connection error: {e.reason}"}
        except Exception as e:
            last_error = str(e)
            continue

    return {"success": False, "error": last_error or "Unable to generate answer from available models."}


# ==============================================================================
# AUTHENTIC, HUMAN-DESIGNED FRONTEND
# ==============================================================================
HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Micro Tutor &bull; Quick Reference</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #111215;
      --surface: #18191e;
      --surface-raised: #202228;
      --border: #2c2e36;
      --border-focus: #4b4e5b;
      --text-main: #ececec;
      --text-secondary: #9ea2ae;
      --text-tertiary: #606470;
      --accent: #e2e8f0;
      --code-bg: #0d0e11;
      --error-bg: #2d1618;
      --error-border: #5c252a;
      --error-text: #fca5a5;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background-color: var(--bg);
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }

    header {
      border-bottom: 1px solid var(--border);
      padding: 0.85rem 1.5rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: var(--surface);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 0.65rem;
    }

    .brand-mark {
      width: 14px;
      height: 14px;
      border-radius: 3px;
      background: var(--text-main);
    }

    .brand-title {
      font-size: 0.95rem;
      font-weight: 700;
      letter-spacing: -0.01em;
      color: var(--text-main);
    }

    .brand-version {
      font-size: 0.75rem;
      font-family: 'JetBrains Mono', monospace;
      color: var(--text-tertiary);
      background: var(--surface-raised);
      padding: 0.15rem 0.4rem;
      border-radius: 4px;
      border: 1px solid var(--border);
    }

    .status-indicator {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.75rem;
      color: var(--text-secondary);
      font-family: 'JetBrains Mono', monospace;
    }

    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 0 2px rgba(16, 185, 129, 0.2);
    }

    main {
      flex: 1;
      max-width: 680px;
      width: 100%;
      margin: 0 auto;
      padding: 2.5rem 1.25rem 3rem 1.25rem;
      display: flex;
      flex-direction: column;
      gap: 1.75rem;
    }

    .hero { margin-bottom: 0.25rem; }

    .hero h1 {
      font-family: 'Newsreader', serif;
      font-weight: 400;
      font-size: 2.15rem;
      line-height: 1.2;
      color: var(--text-main);
      margin-bottom: 0.35rem;
      letter-spacing: -0.01em;
    }

    .hero p {
      font-size: 0.875rem;
      color: var(--text-secondary);
    }

    .controls-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .control-label {
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-tertiary);
    }

    .segmented-control {
      display: inline-flex;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 3px;
      gap: 2px;
    }

    .segment-btn {
      background: transparent;
      border: none;
      color: var(--text-secondary);
      padding: 0.35rem 0.85rem;
      font-size: 0.8rem;
      font-weight: 500;
      border-radius: 6px;
      cursor: pointer;
      font-family: inherit;
      transition: all 0.15s ease;
    }

    .segment-btn:hover { color: var(--text-main); }

    .segment-btn.active {
      background: var(--surface-raised);
      color: var(--text-main);
      font-weight: 600;
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
    }

    .query-box {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 0.75rem 0.85rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      transition: border-color 0.15s;
    }

    .query-box:focus-within {
      border-color: var(--border-focus);
    }

    .input-wrapper {
      position: relative;
      display: flex;
      align-items: center;
    }

    input[type="text"] {
      width: 100%;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text-main);
      font-size: 1.05rem;
      font-family: inherit;
      padding: 0.35rem 0;
    }

    input[type="text"]::placeholder {
      color: var(--text-tertiary);
    }

    .actions-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-top: 0.6rem;
      border-top: 1px solid rgba(255, 255, 255, 0.04);
    }

    .shortcut-hint {
      font-size: 0.72rem;
      color: var(--text-tertiary);
      font-family: 'JetBrains Mono', monospace;
    }

    .submit-button {
      background: #f1f2f4;
      color: #121316;
      border: none;
      padding: 0.45rem 1rem;
      border-radius: 7px;
      font-size: 0.825rem;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 0.4rem;
      transition: opacity 0.15s, transform 0.1s;
    }

    .submit-button:hover:not(:disabled) { opacity: 0.9; }
    .submit-button:active:not(:disabled) { transform: scale(0.98); }
    .submit-button:disabled { opacity: 0.4; cursor: not-allowed; }

    .suggestions {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.45rem;
    }

    .suggestion-label {
      font-size: 0.75rem;
      color: var(--text-tertiary);
      margin-right: 0.2rem;
    }

    .chip {
      background: var(--surface);
      border: 1px solid var(--border);
      color: var(--text-secondary);
      font-size: 0.75rem;
      padding: 0.25rem 0.55rem;
      border-radius: 6px;
      cursor: pointer;
      transition: all 0.15s ease;
    }

    .chip:hover {
      color: var(--text-main);
      border-color: var(--border-focus);
      background: var(--surface-raised);
    }

    /* Skeleton Loading State */
    .skeleton-loader {
      display: none;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.5rem;
      animation: pulse 1.5s infinite ease-in-out;
    }

    @keyframes pulse {
      0% { opacity: 0.6; }
      50% { opacity: 1; }
      100% { opacity: 0.6; }
    }

    .skeleton-line {
      height: 24px;
      width: 45%;
      background: var(--surface-raised);
      border-radius: 4px;
      margin-bottom: 0.75rem;
    }

    .skeleton-sub {
      height: 14px;
      width: 25%;
      background: var(--surface-raised);
      border-radius: 4px;
    }

    /* Answer Display Panel */
    .answer-panel {
      display: none;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
    }

    .panel-header {
      padding: 0.75rem 1rem;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: var(--surface-raised);
    }

    .panel-title {
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-secondary);
    }

    .copy-button {
      background: transparent;
      border: 1px solid var(--border);
      color: var(--text-secondary);
      padding: 0.25rem 0.55rem;
      border-radius: 5px;
      font-size: 0.72rem;
      font-family: inherit;
      cursor: pointer;
      transition: all 0.15s ease;
    }

    .copy-button:hover {
      color: var(--text-main);
      border-color: var(--text-secondary);
    }

    .panel-body { padding: 1.5rem; }

    .editorial-answer {
      font-family: 'Newsreader', Georgia, serif;
      font-size: 2rem;
      font-weight: 400;
      line-height: 1.25;
      color: #ffffff;
      letter-spacing: -0.015em;
    }

    .editorial-meta {
      margin-top: 0.85rem;
      display: flex;
      align-items: center;
      gap: 0.6rem;
      font-size: 0.75rem;
      color: var(--text-tertiary);
      font-family: 'JetBrains Mono', monospace;
    }

    pre.json-view {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.85rem;
      line-height: 1.6;
      color: #93c5fd;
      background: var(--code-bg);
      padding: 1rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      overflow-x: auto;
    }

    .json-key { color: #38bdf8; }
    .json-string { color: #34d399; }
    .json-number { color: #fbbf24; }
    .json-boolean { color: #f472b6; }

    .error-banner {
      display: none;
      background: var(--error-bg);
      border: 1px solid var(--error-border);
      color: var(--error-text);
      padding: 0.85rem 1rem;
      border-radius: 10px;
      font-size: 0.85rem;
      line-height: 1.45;
    }

    .history-section {
      margin-top: 0.5rem;
      border-top: 1px solid var(--border);
      padding-top: 1.25rem;
      display: none;
    }

    .history-header {
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-tertiary);
      margin-bottom: 0.75rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .clear-history-btn {
      background: none;
      border: none;
      font-size: 0.72rem;
      color: var(--text-tertiary);
      cursor: pointer;
      text-decoration: underline;
    }

    .clear-history-btn:hover { color: var(--text-secondary); }

    .history-list {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }

    .history-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 0.6rem 0.85rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 0.825rem;
      cursor: pointer;
      transition: background 0.15s;
    }

    .history-item:hover { background: var(--surface-raised); }

    .history-q {
      color: var(--text-main);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 65%;
    }

    .history-a {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.75rem;
      color: var(--text-secondary);
      max-width: 32%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    footer {
      border-top: 1px solid var(--border);
      padding: 1.25rem;
      text-align: center;
      font-size: 0.75rem;
      color: var(--text-tertiary);
      font-family: 'JetBrains Mono', monospace;
    }
  </style>
</head>
<body>

  <header>
    <div class="brand">
      <div class="brand-mark"></div>
      <div class="brand-title">Micro Tutor</div>
      <span class="brand-version">Reference Console</span>
    </div>
    <div class="status-indicator">
      <span class="status-dot"></span>
      <span id="headerModelBadge">Connecting...</span>
    </div>
  </header>

  <main>
    <section class="hero">
      <h1>Direct Answers. No Commentary.</h1>
      <p>Basic and intermediate questions answered strictly in 1–5 words or structured JSON.</p>
    </section>

    <div class="controls-row">
      <span class="control-label">Response Schema</span>
      <div class="segmented-control">
        <button type="button" class="segment-btn active" id="btnConcise" onclick="setFormat('concise')">Single Answer</button>
        <button type="button" class="segment-btn" id="btnJson" onclick="setFormat('json')">JSON Object</button>
      </div>
    </div>

    <form id="tutorForm">
      <div class="query-box">
        <div class="input-wrapper">
          <input type="text" id="questionInput" placeholder="Ask a question (e.g. Speed of light in vacuum?)" autocomplete="off" required autofocus>
        </div>
        <div class="actions-bar">
          <span class="shortcut-hint">Press <strong>↵ Enter</strong> to lookup</span>
          <button type="submit" class="submit-button" id="submitBtn">
            <span>Lookup</span>
          </button>
        </div>
      </div>
    </form>

    <div class="suggestions">
      <span class="suggestion-label">Examples:</span>
      <button type="button" class="chip" onclick="setQuestion('Powerhouse of the cell?')">Cell powerhouse</button>
      <button type="button" class="chip" onclick="setQuestion('Capital of France?')">France capital</button>
      <button type="button" class="chip" onclick="setQuestion('Time complexity of binary search?')">Binary search complexity</button>
      <button type="button" class="chip" onclick="setQuestion('Formula for Ohm\\'s Law?')">Ohm's Law</button>
    </div>

    <div class="error-banner" id="errorBanner"></div>

    <div class="skeleton-loader" id="skeletonLoader">
      <div class="skeleton-line"></div>
      <div class="skeleton-sub"></div>
    </div>

    <div class="answer-panel" id="answerPanel">
      <div class="panel-header">
        <span class="panel-title" id="panelTitle">Response</span>
        <button type="button" class="copy-button" id="copyBtn" onclick="copyContent()">Copy</button>
      </div>
      <div class="panel-body">
        <div id="outputContent"></div>
        <div class="editorial-meta" id="outputMeta">
          <span>Schema: Concise</span>
          <span>&bull;</span>
          <span id="timestamp"></span>
        </div>
      </div>
    </div>

    <div class="history-section" id="historySection">
      <div class="history-header">
        <span>Session History</span>
        <button type="button" class="clear-history-btn" onclick="clearHistory()">Clear</button>
      </div>
      <div class="history-list" id="historyList"></div>
    </div>
  </main>

  <footer>
    Micro Tutor &bull; Server-side authenticated &bull; Zero external client dependencies
  </footer>

  <script>
    let activeFormat = 'concise';
    let sessionHistory = [];

    // Fetch initial server status & model info
    fetch('/api/status')
      .then(r => r.json())
      .then(info => {
        if (info.model) {
          document.getElementById('headerModelBadge').innerText = info.model;
        }
      })
      .catch(() => {
        document.getElementById('headerModelBadge').innerText = 'Online';
      });

    function setFormat(fmt) {
      activeFormat = fmt;
      document.getElementById('btnConcise').classList.toggle('active', fmt === 'concise');
      document.getElementById('btnJson').classList.toggle('active', fmt === 'json');
    }

    function setQuestion(q) {
      const input = document.getElementById('questionInput');
      input.value = q;
      input.focus();
    }

    function copyContent() {
      const text = document.getElementById('outputContent').innerText;
      navigator.clipboard.writeText(text).then(() => {
        const btn = document.getElementById('copyBtn');
        btn.innerText = 'Copied';
        setTimeout(() => btn.innerText = 'Copy', 1400);
      });
    }

    function clearHistory() {
      sessionHistory = [];
      renderHistory();
    }

    function renderHistory() {
      const section = document.getElementById('historySection');
      const list = document.getElementById('historyList');
      if (sessionHistory.length === 0) {
        section.style.display = 'none';
        list.innerHTML = '';
        return;
      }
      section.style.display = 'block';
      list.innerHTML = '';
      sessionHistory.forEach(item => {
        const el = document.createElement('div');
        el.className = 'history-item';
        el.innerHTML = `
          <span class="history-q">${escapeHtml(item.q)}</span>
          <span class="history-a">${escapeHtml(item.a)}</span>
        `;
        el.onclick = () => setQuestion(item.q);
        list.appendChild(el);
      });
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function syntaxHighlightJson(jsonObj) {
      const json = JSON.stringify(jsonObj, null, 2);
      return json.replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, function (match) {
        let cls = 'json-number';
        if (/^"/.test(match)) {
          if (/:$/.test(match)) {
            cls = 'json-key';
          } else {
            cls = 'json-string';
          }
        } else if (/true|false/.test(match)) {
          cls = 'json-boolean';
        }
        return '<span class="' + cls + '">' + match + '</span>';
      });
    }

    // '/' keyboard shortcut
    window.addEventListener('keydown', (e) => {
      if (e.key === '/' && document.activeElement !== document.getElementById('questionInput')) {
        e.preventDefault();
        document.getElementById('questionInput').focus();
      }
    });

    document.getElementById('tutorForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const input = document.getElementById('questionInput');
      const question = input.value.trim();
      const errorBanner = document.getElementById('errorBanner');
      const answerPanel = document.getElementById('answerPanel');
      const skeletonLoader = document.getElementById('skeletonLoader');
      const outputContent = document.getElementById('outputContent');
      const submitBtn = document.getElementById('submitBtn');

      if (!question) return;

      errorBanner.style.display = 'none';
      answerPanel.style.display = 'none';
      skeletonLoader.style.display = 'block';

      submitBtn.disabled = true;
      submitBtn.innerText = 'Looking up...';

      try {
        const res = await fetch('/api/ask', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            question: question,
            format: activeFormat
          })
        });

        const data = await res.json();
        skeletonLoader.style.display = 'none';

        if (!data.success) {
          errorBanner.innerText = data.error || 'Unable to retrieve answer.';
          errorBanner.style.display = 'block';
        } else {
          if (data.model) {
            document.getElementById('headerModelBadge').innerText = data.model;
          }

          document.getElementById('panelTitle').innerText = 
            data.format === 'json' ? 'Structured JSON' : 'Direct Answer';
          
          let previewAnswer = '';
          if (data.format === 'json') {
            outputContent.innerHTML = `<pre class="json-view"><code>${syntaxHighlightJson(data.data)}</code></pre>`;
            previewAnswer = (typeof data.data === 'object' && data.data.answer) ? data.data.answer : 'JSON';
          } else {
            outputContent.innerHTML = `<div class="editorial-answer">${escapeHtml(data.data)}</div>`;
            previewAnswer = data.data;
          }

          document.getElementById('outputMeta').innerHTML = `
            <span>Schema: ${data.format === 'json' ? 'JSON' : 'Concise'}</span>
            <span>&bull;</span>
            <span>Model: ${data.model || 'Gemini'}</span>
            <span>&bull;</span>
            <span>${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</span>
          `;

          answerPanel.style.display = 'block';

          sessionHistory.unshift({ q: question, a: String(previewAnswer) });
          if (sessionHistory.length > 5) sessionHistory.pop();
          renderHistory();
        }
      } catch (err) {
        skeletonLoader.style.display = 'none';
        errorBanner.innerText = 'Network request failed: ' + err.message;
        errorBanner.style.display = 'block';
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerText = 'Lookup';
      }
    });
  </script>
</body>
</html>
"""


# ==============================================================================
# HTTP SERVER ROUTING (REST API + Static UI)
# ==============================================================================
class TutorHTTPHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        sys.stderr.write(f"[{self.log_date_time_string()}] {format % args}\n")

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path == "/api/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            info = {
                "online": True,
                "model": PRIMARY_MODEL,
                "configured": bool(GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE")
            }
            self.wfile.write(json.dumps(info).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/ask":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length).decode("utf-8")
                req_json = json.loads(body)

                question = req_json.get("question", "")
                output_format = req_json.get("format", "concise")

                result = query_gemini(question, output_format)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(result).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()


# ==============================================================================
# CLI MODE
# ==============================================================================
def run_cli_mode():
    print("==================================================")
    print("      Personal Micro Tutor (CLI Console)")
    print("==================================================")
    if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        print("Note: GEMINI_API_KEY is not set in app.py.")
        key = input("Enter Gemini API Key for this session: ").strip()
        if key:
            globals()["GEMINI_API_KEY"] = key
        else:
            print("Error: API Key is required.")
            sys.exit(1)

    print("\nSelect Format:")
    print("1. Ultra-Concise (1-5 words)")
    print("2. JSON format")
    fmt_choice = input("Choice [1/2] (default 1): ").strip()
    output_format = "json" if fmt_choice == "2" else "concise"

    print("\nType your question (or 'exit' to quit):\n")
    while True:
        try:
            q = input("Query > ").strip()
            if not q:
                continue
            if q.lower() in ["exit", "quit", "q"]:
                print("Goodbye.")
                break

            res = query_gemini(q, output_format)
            if res.get("success"):
                if res.get("format") == "json":
                    print(f"\nJSON Response (Model: {res.get('model')}):")
                    print(json.dumps(res["data"], indent=2))
                else:
                    print(f"\nAnswer: {res['data']}  (Model: {res.get('model')})")
            else:
                print(f"\nError: {res.get('error')}")
            print("-" * 40)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break


# ==============================================================================
# APPLICATION ENTRYPOINT
# ==============================================================================
def start_server(port: int = PORT):
    server = http.server.HTTPServer(("127.0.0.1", port), TutorHTTPHandler)
    url = f"http://localhost:{port}"
    print(f"==================================================")
    print(f"  Micro Tutor Console running at: {url}")
    print(f"  Primary Model: {PRIMARY_MODEL}")
    print(f"  API Key configured: {'[YES]' if (GEMINI_API_KEY and GEMINI_API_KEY != 'YOUR_GEMINI_API_KEY_HERE') else '[NO - please add in app.py]'}")
    print(f"  Press Ctrl+C to stop.")
    print(f"==================================================")

    try:
        webbrowser.open(url)
    except Exception:
        pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.server_close()


if __name__ == "__main__":
    if "--cli" in sys.argv:
        run_cli_mode()
    else:
        start_server()
