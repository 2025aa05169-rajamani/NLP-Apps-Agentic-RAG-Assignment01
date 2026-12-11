# Agentic RAG – Finance & Market Analysis

See `plan.md` (who does what) and `design.md` (architecture).

## Setup
```
python -m venv .venv --system-site-packages
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python scripts/generate_sample_data.py
```
Install Tesseract OCR separately (optional; BLIP caption is the fallback).

## Run
```
uvicorn app.api.main:app --reload --port 8000
streamlit run ui/streamlit_app.py
```

## Test
```
pytest
```

## Ownership
- Dev A: `app/ingestion`, `app/vectorstore`, `scripts`
- Dev B: `app/llm`, `app/agent`, `app/tools`
- Dev C: `app/api`, `app/tracing`, `app/multiagent`, `ui`, `tests`

Work against `app/schemas.py`; use `tests/fakes.py` for mocks.
