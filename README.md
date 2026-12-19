# PulseLens AI — GenAI Sentiment Analysis & Customer Insights

[![CI](https://github.com/utkarshcc2/PulseLens-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/utkarshcc2/PulseLens-AI/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-Analytics-150458?logo=pandas&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-6%20Visualizations-FF6384?logo=chartdotjs&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

A dark-aesthetic, **online + offline** GenAI Sentiment Analysis & Customer Insights web platform built with **Python, FastAPI, Pandas, openpyxl, Chart.js**, and a custom **Midnight-Aurora** glass UI.

Upload **Excel (`.xlsx`) or CSV** customer feedback files (or explore the built-in e-commerce dataset immediately), classify sentiment with **confidence scores, emotions, and issue categories**, visualize insights across **6 interactive Chart.js charts**, review the **AI Executive Summary & Priority Fix Queue**, chat with your dataset in **AI Copilot**, draft empathetic customer replies, and export analyzed results as CSV.

---

## Screenshots

### 1. Midnight-Aurora Hero, Live Workspace & Key Metrics
![PulseLens AI Hero and Key Metrics](docs/screenshots/hero-overview.png)

### 2. Analytics Studio — 6 Interactive Chart.js Visualizations
![PulseLens AI 6-Chart Analytics Studio](docs/screenshots/analytics-studio.png)

### 3. GenAI Workspace — AI Copilot, Reply Studio & Single Tester
![PulseLens AI Copilot and Lab](docs/screenshots/ai-copilot.png)

---

## Architecture Overview

```mermaid
flowchart LR
    U["CSV / Excel Upload or Built-In Demo"] --> IO["Pandas + openpyxl Ingestion & Column Auto-Detection"]
    IO --> ENG{"Offline NLP or Online LLM"}
    ENG -- "Default (Zero API Key)" --> OFF["Lexicon + Negation + Contrastive Scorer"]
    ENG -- "Optional (Gemini / Groq / OpenAI / Ollama)" --> ON["httpx LLM Client + Auto Fallback"]
    OFF --> INS["AI Insights: Summary, Emotions, Issues & Priority Fix Queue"]
    ON --> INS
    INS --> KPI["4 Color-Accented KPI Cards"]
    INS --> C6["6 Interactive Chart.js Visualizations"]
    INS --> EXP["Reviews Explorer + Search/Filter + CSV Export"]
    INS --> LAB["AI Copilot: Ask Dataset AI, Reply Studio & Single Tester"]
```

---

## Key Features

- **Dual Inference Engine (`offline` / `online`):**
  - **Offline NLP (Default — Zero API Key Needed):** Deterministic lexicon scoring with negation window handling, intensifiers, contrastive clause weighting (`but`/`however`), star-rating calibration, emotion classification, issue categorization, keyword extraction, confidence estimation, and templated replies ([app/analyzer.py](app/analyzer.py)).
  - **Online LLM (Optional via `httpx`):** Supports **Google Gemini** (`gemini-2.0-flash`), **Groq** (`llama-3.3-70b-versatile`), **OpenAI** (`gpt-4o-mini`), and local **Ollama** (`llama3.2`) with automatic graceful fallback to offline NLP when keys are missing or upstream calls fail.
- **Smart Batch CSV / Excel Ingestion:** Upload `.csv` or `.xlsx` files via Pandas + `openpyxl` with automatic column detection for review text, rating/stars, date, and product ([app/data_io.py](app/data_io.py)).
- **Midnight-Aurora Dark Glass UI:**
  - **Section 01 · Hero:** Instant demo workspace summary + quick actions.
  - **Section 02 · Key Metrics:** 4 color-accented KPI cards (*Total Reviews*, *Positive Rate*, *Avg Confidence*, *Top Issue*).
  - **Section 03 · AI Insights:** Synthesized **AI Executive Summary** + action-ranked **Priority Fix Queue** (`High` / `Medium` / `Low` badges).
  - **Section 04 · Analytics Studio (6 Interactive Charts):** Filter pills (`All`, `Positive`, `Neutral`, `Negative`) + **Sentiment Split** (donut), **Sentiment Trend** (multi-line/area), **Issue Categories** (stacked bar), **Emotion Distribution** (bar), **Rating vs Sentiment** (grouped bar), and **Confidence Score** (histogram).
  - **Reviews Explorer:** Live search, sentiment filters, inline AI suggested replies, and downloadable CSV export.
  - **AI Copilot & Lab:** `Ask Dataset AI`, `Reply Studio`, and `Single Tester` sandbox with quick-prompt chips and confidence meter.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service status, version, active mode/provider, cached review count |
| `GET` | `/api/mode` | Inspect current inference mode and configured LLM providers |
| `POST` | `/api/mode` | Switch between `offline` and `online` LLM providers |
| `GET` | `/api/demo` | Load and analyze the built-in e-commerce sample dataset |
| `POST` | `/api/upload` | Upload `.csv` or `.xlsx` for batch sentiment analysis |
| `POST` | `/api/analyze` | Analyze a single review with confidence, emotion, issue, and AI reply |
| `GET` | `/api/export` | Download analyzed reviews as CSV (optional `?sentiment=` filter) |

---

## Project Structure

```text
PulseLens-AI/
├── .github/workflows/ci.yml           # Automated CI: Ruff, Mypy, Pytest
├── docs/screenshots/                  # Live UI showcase screenshots
│   ├── hero-overview.png
│   ├── analytics-studio.png
│   └── ai-copilot.png
├── app/
│   ├── main.py                        # FastAPI server & REST API endpoints
│   ├── analyzer.py                    # Offline NLP + Online LLM analyzer engine
│   ├── data_io.py                     # Pandas/openpyxl CSV & Excel ingestion
│   ├── insights.py                    # Executive summary & priority fix queue
│   ├── demo_data.py                   # Built-in realistic e-commerce dataset
│   ├── config.py                      # Environment & provider configuration
│   └── schemas.py                     # Pydantic request/response schemas
├── static/
│   ├── index.html                     # Midnight-Aurora SPA layout
│   ├── styles.css                     # Dark glass theme & responsive grid
│   └── app.js                         # Chart.js studio, filters & AI Copilot UI
├── tests/
│   ├── test_analyzer.py               # Sentiment, negation & issue tests
│   └── test_api.py                    # FastAPI endpoint integration tests
├── sample_100_customer_reviews.csv    # Ready-to-upload 100-review test CSV
├── PulseLens_AI_Interview_Notes.pdf   # Architecture & interview Q&A notes
├── Dockerfile                         # Production container (non-root user)
├── render.yaml                        # 1-click Render Blueprint config
├── requirements.txt                   # Runtime dependencies
├── requirements-dev.txt               # Dev/QA dependencies
├── LICENSE                            # MIT License
└── pyproject.toml                     # Ruff, Mypy & Pytest config
```

---

## Quick Start (60-Second Setup — Zero API Keys Needed)

```powershell
# 1. Clone the repository
git clone https://github.com/utkarshcc2/PulseLens-AI.git
cd PulseLens-AI

# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt
# or for dev/tests: pip install -r requirements-dev.txt

# 4. Run the web app
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in your browser. Interactive Swagger docs are available at **http://127.0.0.1:8000/docs**. You can also test batch upload using the included [sample_100_customer_reviews.csv](sample_100_customer_reviews.csv).

### Optional Online LLM Environment Variables

```powershell
$env:PULSELENS_MODE = "online"
$env:PULSELENS_PROVIDER = "gemini"   # gemini | groq | openai | ollama
$env:GEMINI_API_KEY = "your-key-here"
```

---

## Verification

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe .
.\.venv\Scripts\pytest.exe -v --tb=short
```

---

## Live Cloud Deployment

- **Render (1-Click Blueprint via [`render.yaml`](render.yaml)):**
  1. Sign in to [Render](https://render.com) with GitHub → **New +** → **Blueprint** → select `utkarshcc2/PulseLens-AI`.
  2. Click **Apply** — Render installs dependencies, verifies `/health`, and publishes a public `https://...onrender.com` URL.
- **Docker:**
  ```bash
  docker build -t pulselens-ai .
  docker run -p 8000:8000 pulselens-ai
  ```

---

## Interview Notes

See [`PulseLens_AI_Interview_Notes.pdf`](PulseLens_AI_Interview_Notes.pdf) for a concise architecture walkthrough and interview Q&A.
