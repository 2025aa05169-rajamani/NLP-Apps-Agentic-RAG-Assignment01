# Agentic RAG – Finance & Market Analysis (Group 113)

NLP Applications (S1-26_AIMLCZG519), Assignment 1. An agent reads each finance question,
chooses a tool (vector search with a file-type filter, query decomposer, calculator, web
search), and answers with citations. A Streamlit page shows the answer and the agent's
step-by-step trace side by side.

- Architecture, chunking and retrieval choices, Task B design: `design.md`
- Team split and milestones: `plan.md`
- Dataset files and where each came from: `data/SOURCES.md`

## Folder structure

| Folder | What it holds |
|---|---|
| `app/ingestion/` | PDF, .txt and image loaders (RapidOCR + BLIP caption), chunking |
| `app/vectorstore/` | ChromaDB store, BGE-small embeddings, MMR retrieval, file-type filter |
| `app/llm/` | Local Hugging Face LLM (Qwen2.5-1.5B-Instruct by default) |
| `app/agent/` | LangGraph ReAct loop, routing rules, iteration limit, citation check |
| `app/tools/` | vector_search, decompose_query, calculator, web_search |
| `app/api/` | FastAPI: /ingest, /chat (streamed steps), /traces, /stats, /health |
| `app/tracing/` | Trace saving, JSON/CSV export, tool-usage and latency stats |
| `app/multiagent/` | Task B placeholders (switched off by default) |
| `ui/` | Streamlit page |
| `scripts/` | `run_lab_tests.py` (lab test run), `html_to_txt.py` (builds the .txt data file), retrieval check scripts |
| `data/sample/` | The dataset: long PDFs, short PDFs, .txt, images |
| `results/<BITS_ID>/` | Each member's lab test output (see `results/README.md`) |
| `tests/` | Unit tests with a fake LLM and fake store |

## Setup (BITS virtual lab, Python 3.10)

The lab's own Python is 3.9 (too old for this code) and conda's is 3.13 without PyTorch, so create a
Python 3.10 environment inside ~/workspace (only ~/workspace survives a VM restart):

```bash
cd ~/workspace

git clone https://github.com/2025aa05169-rajamani/NLP-Apps-Agentic-RAG-Assignment01.git

cd NLP-Apps-Agentic-RAG-Assignment01

conda create -p ~/workspace/conda-rag -c conda-forge --override-channels python=3.10 -y

conda activate ~/workspace/conda-rag

pip install torch --index-url https://download.pytorch.org/whl/cpu

pip install -r requirements-lab.txt
```

Settings for every new terminal (they keep models, database and traces out of the repo):

```bash
conda activate ~/workspace/conda-rag
cd ~/workspace/NLP-Apps-Agentic-RAG-Assignment01
export BITS_ID=<your BITS ID>
export HF_HOME=~/workspace/hf_cache
export CHROMA_DIR=~/workspace/run/chroma
export TRACE_DIR=~/workspace/run/traces
export TOOL_TIMEOUT_S=120
```

Other settings and their defaults are in `.env` and `app/config.py`.

## Run

1. Scripted tests (unit tests, ingestion of `data/sample`, 7 fixed questions; outputs in `results/$BITS_ID/`):

   ```bash
   python scripts/run_lab_tests.py --id $BITS_ID
   ```

2. Web app, in two terminals:

   ```bash
   uvicorn app.api.main:app --host 0.0.0.0 --port 8000
   streamlit run ui/streamlit_app.py --server.headless true --server.port 8501
   ```

   Open http://localhost:8501. Upload files in the sidebar and click Ingest, then ask a question.
   The Stats & Export tab downloads the trace (JSON/CSV) and the tool-usage and latency stats (JSON/CSV).

3. Unit tests only: `python -m pytest -q`

## Commit your lab results

```bash
git add results/$BITS_ID
git commit -m "Lab results $BITS_ID"
git push
```

Add only your own `results/<BITS_ID>/` folder, never `git add .`.

## Ownership

- Dev A (data and vector DB): `app/ingestion`, `app/vectorstore`, `scripts`
- Dev B (agent and tools): `app/llm`, `app/agent`, `app/tools`
- Dev C (API, UI, ops): `app/api`, `app/tracing`, `app/multiagent`, `ui`, `tests`
