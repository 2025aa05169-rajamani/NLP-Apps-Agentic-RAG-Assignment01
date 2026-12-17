# Development Plan – Agentic RAG (Finance & Market Analysis)

## 1. Team split (parallel, contract-first)
All three developers code against the contracts in `app/schemas.py` and the interfaces in `app/*/base.py`. Contracts are frozen at end of Day 1; changes need all-hands agreement.

| Dev | Ownership | Folders |
|---|---|---|
| **Dev A – Data & Vector DB** | Multi-format ingestion, OCR/vision, chunking, embeddings, Chroma store, sample data | `app/ingestion/`, `app/vectorstore/`, `scripts/`, `data/` |
| **Dev B – Agent & Tools** | LLM wrapper, LangGraph ReAct agent, routing, 4 tools, guards (max-iter, timeouts) | `app/llm/`, `app/agent/`, `app/tools/` |
| **Dev C – API, UI, Ops & Task B** | FastAPI + SSE, Streamlit UI, trace export, stats, multi-agent/HITL/cache placeholders, docs | `app/api/`, `app/multiagent/`, `app/tracing/`, `ui/`, `tests/` |

## 2. Interfaces (the integration points)
- `VectorStore.add_chunks(list[Chunk])`, `.search(query, k, file_types, filters) -> list[RetrievedChunk]`, `.stats()` — A implements, B/C consume.
- `Tool.run(input: dict) -> ToolResult` — B implements, registry in `app/tools/__init__.py`.
- `AgentRunner.stream(AgentRequest) -> Iterator[TraceStep]` — B implements, C streams as SSE.
- `ingest_files(paths) -> IngestReport` — A implements, C exposes at `POST /ingest`.
- `TraceRecorder` — C implements; B emits steps into it.

Each dev can work with mocks: `FakeVectorStore`, `FakeLLM` (in `tests/fakes.py`).

## 3. Milestones
| Day | Dev A | Dev B | Dev C |
|---|---|---|---|
| 1 | Repo env, freeze schemas, sample-data script | Same; LLM interface + FakeLLM | Same; API skeleton, Streamlit layout w/ mock data |
| 2–3 | Loaders: PDF (long/short), TXT; chunking | Calculator + Vector tool; ReAct prompt/parser | `/chat` SSE, trace recorder, UI two-column view |
| 4–5 | Image: RapidOCR + BLIP; Chroma persistence; metadata | Decomposer, Web fallback, router; LangGraph wiring | `/ingest` bulk upload, trace toggle, JSON/CSV export |
| 6 | Retrieval tuning (k, MMR, threshold), eval set | Guards, error handling, citations | Stats/latency dashboard, Task B toggle |
| 7 | Integration, E2E on VM | Integration | Integration, README, demo, report |

## 4. Task A work breakdown
**Dev A**
1. Loaders: `pypdf`/`pdfplumber` (page numbers kept), `.txt`, images (RapidOCR + BLIP caption; merge text).
2. Chunking: long PDF 800 tokens/120 overlap; short PDF/TXT 400/60; image = one chunk per OCR block ≤400. Justification in `design.md` §5.
3. Embeddings: `BAAI/bge-small-en-v1.5` (384-d, CPU friendly), normalized.
4. Chroma collection with metadata `{source, file_type, page, chunk_id, doc_class}`.
5. Sample data generator; retrieval evaluation (hit@k).

**Dev B**
1. `LLM` interface; `HFLocalLLM` (Qwen2.5-1.5B-Instruct default for CPU; 3B optional, 4-bit optional on GPU), `OpenAICompatLLM` optional.
2. LangGraph graph: `reason → act → observe → (loop | finish)`; max_iterations=6; per-tool timeout.
3. Tools: `vector_search`, `decompose_query`, `calculator`, `web_search`.
4. Routing prompt + deterministic heuristics fallback (numbers → calculator; low retrieval score → web).
5. Context budget manager (truncate observations, summarise scratchpad).
6. Final answer with `[source:page]` citations and verification pass.

**Dev C**
1. FastAPI: `POST /ingest`, `POST /chat` (SSE), `GET /traces`, `GET /traces/{id}/export?fmt=json|csv`, `GET /stats`, `GET /health`.
2. Streamlit: upload (multi-file), trace toggle, two-column layout, export buttons, stats, Task B toggle.
3. Trace recorder: per-step latency, tool usage counts, persisted to `data/traces/`.
4. Error handling: structured errors, iteration cap surfaced to UI.
5. Tests and README.

## 5. Task B work (Dev C leads, A and B contribute)
- Design in `design.md` §9–11 (supervisor-worker, HITL, cost/latency).
- Placeholder code in `app/multiagent/` (supervisor, workers, HITL gate, caches), disabled by default.
- UI toggles: "Show Task B design" and "Mode: single-agent / multi-agent (placeholder)".

## 6. Definition of done
- 4 file types ingested; filter by file type works.
- Agent answers with citations; trace shows Thought→Action→Observation.
- ≥3 tools used in demo queries; iteration limit demonstrated.
- JSON/CSV export works; latency breakdown visible.
- Runs on Python 3.10 VM with listed stack.

## 7. Risks
| Risk | Mitigation |
|---|---|
| Small local LLM emits bad JSON | Strict parser + retry + heuristic router |
| RapidOCR model/package missing | BLIP caption fallback; `pip install rapidocr-onnxruntime` |
| Slow CPU inference | Smaller model option (`Qwen2.5-1.5B`), caching |
| Context overflow | Budget manager, top-k=4, chunk caps |
| Dependency conflicts with TF/Keras | Separate pip groups; no TF use in app |

## 8. Git workflow
Branches `dev-a/*`, `dev-b/*`, `dev-c/*`; PRs reviewed by one other dev; schema changes via PR to `app/schemas.py` only.
