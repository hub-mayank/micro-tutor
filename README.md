# 📖 Micro Tutor · Quick Reference Console

A distraction-free, minimalist AI-powered reference tutor that provides **ultra-concise (1–5 word)** or **structured JSON** answers to basic and intermediate questions.

Built as a **single-file Python application** using the standard library only — no pip dependencies required.

---

## 🚀 Quick Start

### Web Interface (Default)
```bash
python3 app.py
```
Opens automatically at **http://localhost:8000**

### Terminal CLI Console
```bash
python3 app.py --cli
```

---

## 🔑 API Key Setup

The app uses the **Google Gemini API**. Set your key one of two ways:

**Option 1 – Environment variable (recommended):**
```bash
export GEMINI_API_KEY="AIzaSy..."
python3 app.py
```

**Option 2 – Edit `app.py` directly (line 23):**
```python
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip() or "YOUR_KEY_HERE"
```

---

## 🔒 Security & Privacy

- **Server-Side Only**: The Gemini API key lives strictly in Python. It is never sent to or exposed in the browser.
- **XSS Prevention**: All user inputs are HTML-escaped before display.

---

## 🤖 AI Model & Fallback Strategy

| Priority | Model | Role |
|---|---|---|
| 1st | `gemini-3.8-flash` | Primary |
| 2nd | `gemini-3.5-flash` | Fallback on 429/503 |
| 3rd | `gemini-flash-latest` | Final fallback |

The app automatically retries on rate-limit (429) and server-overload (503) errors.

---

## 🎨 Interface Features

| Feature | Description |
|---|---|
| **Two output modes** | Single Answer (1–5 words) or JSON Object |
| **Syntax-highlighted JSON** | Color-coded key/value display |
| **Session history tray** | Remembers last 5 queries |
| **Copy to clipboard** | One-click answer copying |
| **Keyboard shortcuts** | `Enter` to submit, `/` to focus search |
| **Skeleton loader** | Visual feedback during API calls |

---

## 🗂️ Project Structure

```
Gen-AI/
├── app.py           ← Entire application (backend + frontend)
├── README.md        ← This file
└── .env.example     ← API key configuration template
```

---

## 📋 Requirements

- Python 3.8 or higher
- A valid Google Gemini API key
- Internet connection (for Gemini API calls)
- No pip packages required

---

## 🧑‍💻 Architecture

```
Browser (HTML/CSS/JS)
    │
    ├── GET  /              → Serves embedded HTML UI
    ├── GET  /api/status    → Returns model info & health
    └── POST /api/ask       → Accepts {question, format}
                                └── Calls Gemini REST API
                                    └── Returns {success, data, model}
```

---

*Semester 3 · Generative AI Project · Personal Micro Tutor*
