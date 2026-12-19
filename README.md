# PulseLens AI

**GenAI-Powered Sentiment Analysis & Customer Insights** — a responsive FastAPI + Chart.js web application with zero-API-key offline NLP and optional online LLM orchestration (Gemini, Groq, OpenAI, or Ollama).

## Features

- **Dual Inference Engine (`offline` / `online`):**
  - **Offline NLP (Default):** Deterministic lexicon scoring with negation window handling, intensifiers, contrastive clause weighting (`but`/`however`), star-rating calibration, emotion classification, issue categorization, keyword extraction, confidence estimation, and templated replies.
  - **Online LLM (Optional via `httpx`):** Supports Google Gemini (`gemini-2.0-flash`), Groq (`llama-3.3-70b-versatile`), OpenAI (`gpt-4o-mini`), and local Ollama (`llama3.2`) with automatic graceful fallback to offline NLP when keys are missing or upstream calls fail.
- **Batch CSV / Excel Ingestion:** Upload `.csv` or `.xlsx` files via Pandas + `openpyxl` with smart column auto-detection (`review`/`text`/`comment`, `rating`/`stars`, `date`, `product`).
- **Midnight-Aurora Dark Glass UI:**
  - Responsive top navigation (`Home`, `Dashboard`, `Reviews Explorer`, `Single Analyzer`), tech pill, mode switcher, and upload CTA.
  - **Hero Welcome Strip** with quick-action pills.
  - **4 Color-Accented KPI Cards:** Total Reviews, Positive Rate, Avg Confidence, Top Issue.
  - **AI Insights:** Synthesized Executive Summary + Priority Fix Queue (`High` / `Medium` / `Low` badges).
  - **Analytics Studio:** Sentiment filter pills (`All`, `Positive`, `Neutral`, `Negative`) + 6 interactive **Chart.js** visualizations (Sentiment Split donut, Sentiment Trend line, Issue Categories stacked bar, Emotion Distribution bar, Rating vs Sentiment grouped bar, Confidence Score histogram).
  - **Reviews Explorer:** Live search, sentiment filter, inline AI suggested replies, and downloadable CSV export.
  - **Single Review Analyzer:** Real-time test sandbox with preset examples, confidence meter, extracted keywords, and copyable AI reply.

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service status, version, active mode/provider, cached review count |
| `GET` | `/api/mode` | Inspect current inference mode and configured LLM providers |
| `POST` | `/api/mode` | Switch between `offline` and `online` LLM providers |
| `GET` | `/api/demo` | Load and analyze the built-in 32-row e-commerce sample dataset |
| `POST` | `/api/upload` | Upload `.csv` or `.xlsx` for batch sentiment analysis |
| `POST` | `/api/analyze` | Analyze a single review with confidence, emotion, issue, and AI reply |
| `GET` | `/api/export` | Download analyzed reviews as CSV (optional `?sentiment=` filter) |

## Quick Start (Local)

```powershell
# 1. Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# 2. Run the app
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

Open `http://127.0.0.1:8000` in your browser. Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Optional Online LLM Environment Variables

```powershell
$env:PULSELENS_MODE = "online"
$env:PULSELENS_PROVIDER = "gemini"   # gemini | groq | openai | ollama
$env:GEMINI_API_KEY = "your-key-here"
```

## Quality Checks

```powershell
.\.venv\Scripts\mypy.exe .
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\pytest.exe
```

## Deployment

### Docker
```bash
docker build -t pulselens-ai .
docker run -p 8000:8000 pulselens-ai
```

### Render
Push this repository to GitHub and create a **Blueprint** on Render using [`render.yaml`](render.yaml).

## Interview Notes
See [`PulseLens_AI_Interview_Notes.pdf`](PulseLens_AI_Interview_Notes.pdf) for a concise architecture walkthrough and interview Q&A.
