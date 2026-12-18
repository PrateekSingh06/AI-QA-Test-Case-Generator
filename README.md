# Spec2Test AI — AI Test Case Generator

A full-stack **AI Test Case Generator** web application built with **React.js**, **Python Flask**, and **SQLite**.

## Project Structure

```text
ai test case generator/
├── backend/
│   ├── __init__.py
│   ├── app.py                # Flask REST API, error handlers, static UI serving
│   ├── config.py             # App config, SQLite path, optional LLM env settings
│   ├── database.py           # SQLite schema & CRUD persistence helpers
│   ├── exporter.py           # CSV (UTF-8 BOM) & formatted Excel (.xlsx) exporter
│   ├── generator.py          # Domain-aware NLP test case generator (+ optional OpenAI/Ollama)
│   ├── validators.py         # Request validation & structured error classes
│   ├── requirements.txt      # Python dependencies
│   └── tests/
│       └── test_api.py       # Pytest API, DB, export & error handling tests
├── frontend/
│   ├── package.json          # React + Vite configuration
│   ├── vite.config.js        # Dev proxy to Flask (:5000)
│   ├── index.html            # Vite HTML entry
│   ├── local_runtime.html    # Zero-build React 18 runtime served by Flask when dist/ is absent
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api/client.js
│       ├── components/
│       │   ├── DashboardStats.jsx
│       │   ├── ErrorBanner.jsx
│       │   ├── FilterBar.jsx
│       │   ├── Header.jsx
│       │   ├── HistorySidebar.jsx
│       │   ├── RequirementForm.jsx
│       │   └── TestCaseTable.jsx
│       └── styles/app.css
├── run_local.py              # Single-command local runner
└── README.md
```

## Features

- **Requirement Input & Quick Samples**: Enter project titles, domain focus, and requirements with live validation.
- **Automated Test Case Generation**: Produces **Positive**, **Negative**, and **Boundary** test cases with sequential `TC-001` IDs, test scenarios, numbered steps, expected results, and priorities (`High`, `Medium`, `Low`).
- **Numeric Boundary Extraction**: Automatically parses min/max ranges, file size limits, and retry thresholds from requirement text into exact Boundary Value Analysis tests.
- **SQLite Persistence**: Saves every generation run and supports inline priority/status updates, editing, and deletion.
- **CSV & Excel (.xlsx) Export**: Download complete or filtered suites with styled Excel headers, color-coded badges, and a summary sheet.
- **Optional External AI**: Works 100% locally offline via its built-in NLP engine, and optionally uses `OPENAI_API_KEY` or local `OLLAMA_URL` when configured.

## Running Locally

### Option 1: Single Command (Python Flask + Built-in React Dashboard)

```powershell
.\.venv\Scripts\python.exe run_local.py
```

Open `http://127.0.0.1:5000` in your browser.

### Option 2: Vite React Dev Server + Flask Backend (if Node.js is installed)

Terminal 1 (Backend):
```powershell
.\.venv\Scripts\python.exe run_local.py
```

Terminal 2 (Frontend):
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```
