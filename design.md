# Design – Agentic RAG for Finance & Market Analysis

## 1. Goals
An autonomous agent inspects a query and chooses among tools (vector search, decomposer, calculator, web fallback), then produces a cited, verified answer. Everything streams to a UI that shows the answer and the trace side by side.

## 2. Environment constraints
Python 3.10; PyTorch, NumPy, Pandas, OpenCV, Matplotlib available on the VM. TensorFlow/Keras are not used by the app. All models run locally via PyTorch.

## 3. Architecture
```
Streamlit UI ──HTTP/SSE──> FastAPI ──> AgentRunner (LangGraph)
   upload, trace toggle        │            │  tools: vector_search | decompose | calculator | web_search
   export, Task B toggle       │            └─> LLM (HF local, pluggable)
                               ├─> Ingestion pipeline ─> ChromaDB (bge-small embeddings)
                               └─> TraceRecorder ─> data/traces/*.json
```

## 4. Components
| Component | Module | Notes |
|---|---|---|
| Config | `app/config.py` | env-driven pydantic settings |
| Contracts | `app/schemas.py` | Chunk, TraceStep, AgentRequest, IngestReport |
| LLM | `app/llm/` | `LLM.generate(messages)->str`; `HFLocalLLM` default Qwen2.5-1.5B-Instruct (CPU-friendly; 3B optional) |
| Ingestion | `app/ingestion/` | loaders, OCR, chunking, pipeline |
| Vector store | `app/vectorstore/chroma_store.py` | persistent, metadata filter |
| Tools | `app/tools/` | uniform `Tool` interface |
| Agent | `app/agent/graph.py` | LangGraph ReAct |
| Tracing | `app/tracing/` | recorder, export, stats |
| API | `app/api/main.py` | FastAPI |
| Multi-agent (Task B) | `app/multiagent/` | placeholders |
| UI | `ui/streamlit_app.py` | two-column layout |

## 5. Ingestion, chunking and retrieval (mandatory justification)
| Type | Extraction | Chunking | Rationale |
|---|---|---|---|
| Long PDF (e.g., 10-K, tax guide) | pdfplumber per page | 800 tokens (~3200 chars), 120 overlap (15%), split on paragraph/sentence boundaries | Keeps whole sections/tables coherent; overlap preserves cross-boundary context |
| Short PDF (fact sheet) | pdfplumber | 400 / 60 | Dense content; smaller chunks give precise hits |
| TXT (FAQ, articles) | UTF-8 read | 400 / 60, FAQ split by Q/A | Q&A pairs stay intact |
| Image (table screenshot, flyer) | Pillow decode → RapidOCR (ONNX) **and** BLIP caption | OCR text ≤400 tokens; caption stored as separate chunk | OCR captures numbers; caption captures layout/chart meaning |

- **Embedding:** `BAAI/bge-small-en-v1.5` (384-d, ~130MB, CPU-friendly, strong retrieval for its size), normalized, cosine. Queries use the BGE instruction prefix.
- **Retrieval:** top-k = 4 (fetch 12, MMR rerank λ=0.5), similarity threshold 0.35; below threshold → tool reports "low confidence", agent may fall back to web.
- **Metadata filter:** `file_type ∈ {pdf_long, pdf_short, txt, image}`.
- **Preventing context overflow in multi-step reasoning:**
  1. Observation cap: each tool output ≤ 1,500 tokens (4 chunks × ~350 tokens trimmed).
  2. Scratchpad compaction: older observations are replaced by one-line summaries once the prompt exceeds 70% of the context window (Qwen 8k budget used: system 600 + question 200 + scratchpad ≤3,500 + final context ≤2,500).
  3. Hard cap of 6 iterations.
  4. Chunk sizes chosen so 4 chunks + history always fit.
  5. Dedupe chunks already seen in earlier steps.

## 6. Agent workflow (LangGraph)
State: `question, scratchpad, steps[], iteration, final_answer, error`.
```
START → reason → (action?) → act → observe → reason ...
                 └ final  → verify → END
iteration ≥ max_iterations → force_finish (best-effort answer + warning)
```
- `reason`: LLM emits JSON `{"thought","action","action_input"}` or `{"final_answer"}`. Parser retries once, then falls back to heuristics.
- Routing heuristics: arithmetic/ratios → `calculator`; compound query ("compare", "and", multiple clauses) → `decompose_query`; file-type hint ("in the PDF/image") → filtered `vector_search`; low score or "latest/today" → `web_search`.
- `verify`: checks that each cited `[source:page]` exists in retrieved chunks; flags unsupported claims.
- Errors: tool exceptions become observations (`ERROR: ...`); timeouts 30s per tool.

## 7. Tools
| Tool | Input | Output |
|---|---|---|
| `vector_search` | `query, k, file_types?` | chunks with source/page/score |
| `decompose_query` | `question` | list of sub-questions (LLM, JSON) |
| `calculator` | `expression` | number (safe AST evaluator, no `eval`) |
| `web_search` | `query, max_results` | DuckDuckGo snippets + URLs |

## 8. API
| Endpoint | Purpose |
|---|---|
| `POST /ingest` (multipart, many files) | bulk ingest, returns IngestReport |
| `POST /chat` (SSE) | events: `step`, `answer`, `error`, `done` |
| `GET /traces`, `GET /traces/{id}/export?fmt=json\|csv` | export |
| `GET /stats` | tool usage counts, latency breakdown |
| `GET /config` | feature flags (multi-agent availability) |

`TraceStep`: `{trace_id, idx, type: thought|action|observation|final|error, tool, content, chunks[], latency_ms, ts}`.

## 9. UI
Sidebar: multi-file uploader, file-type filter, Trace toggle, max-iterations, **Mode** (single-agent / multi-agent placeholder), **Show Task B design** checkbox, export buttons. Main: two columns – left Final Answer + citations; right Execution Trace (expanders per step, retrieved chunks, latency). Stats tab shows tool usage and latency chart.

## 10. Task B – Multi-Agent Platform (design)
### 10.1 Supervisor–worker
- **Supervisor** (LangGraph router): classifies query, plans, delegates, aggregates.
- **Retriever Agent:** vector search + decomposition + web fallback.
- **Fact-Checker Agent:** validates numbers (calculator) and claims against sources; returns `supported|unsupported|conflict` with evidence.
- **Synthesizer Agent:** writes final cited answer from verified facts.
- Loop: Supervisor → Retriever → Fact-Checker → (retry Retriever if unsupported, max 2) → Synthesizer.
- Placeholder: `app/multiagent/supervisor.py`, `workers.py` (stubs returning the single-agent result).

### 10.2 HITL guardrails
Checkpoints (`app/multiagent/hitl.py`): (1) top retrieval score < threshold; (2) web search on potentially sensitive/financial-advice queries; (3) fact-checker conflict; (4) answers with trading/tax recommendations. The graph pauses via LangGraph `interrupt`, UI shows Approve / Edit / Reject, decision logged in the trace.

### 10.3 Cost & latency
- Tool-call cache (LRU + TTL; key = tool+normalized args).
- Semantic cache: embed query, reuse answer if cosine ≥ 0.92 and index version unchanged (invalidate on ingest).
- Model routing: simple/factual queries → small model (Qwen2.5-1.5B); complex/multi-hop → 3B/7B.
- Others: batch embeddings, parallel sub-question retrieval, early stop when confidence high.
- Placeholder: `app/multiagent/cache.py`, `routing.py`.

## 11. Testing and evaluation
Unit tests per tool, ingestion per file type, mock-LLM graph test, API SSE test, 20-question eval (hit@k, answer groundedness, avg latency).

## 12. Non-functional
Local-only data; no API keys needed (except optional). Config via `.env`. Logs structured JSON.
