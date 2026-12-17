# Agentic RAG - Finance & Market Analysis

See `plan.md` (who does what) and `design.md` (architecture).

## Setup

```bash
python3 -m venv .venv --system-site-packages
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/generate_sample_data.py
```

On Windows, activate with `.venv\Scripts\activate` and copy `.env.example` to `.env`.
Image OCR uses RapidOCR (`rapidocr-onnxruntime`, installed by pip; no system binary
needed). BLIP image captioning is
also attempted for images and requires model access on first use.

## Run

Start the API and UI in separate terminals:

```
uvicorn app.api.main:app --reload --port 8000
streamlit run ui/streamlit_app.py
```

Set `API_URL` in the environment (or `.env`) if the API is not at
`http://localhost:8000`.

## Test

```
python -m pytest
```

## Ownership
- Dev A: `app/ingestion`, `app/vectorstore`, `scripts`
- Dev B: `app/llm`, `app/agent`, `app/tools`
- Dev C: `app/api`, `app/tracing`, `app/multiagent`, `ui`, `tests`

Work against `app/schemas.py`; use `tests/fakes.py` for mocks.

## Assignment guide

See [`GUIDE.html`](GUIDE.html) for the full design and Dev A/B/C task walkthrough.
[`DEV_C_GUIDE.html`](DEV_C_GUIDE.html) gives a shorter API, UI, and operations reference.

The retrieval evaluation contains 20 sample-data queries:

```bash
python scripts/eval_retrieval.py
```

It ingests the generated sample files and loads the embedding model on first run.
