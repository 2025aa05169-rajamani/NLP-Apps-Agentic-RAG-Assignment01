"""FastAPI app. Owner: Dev C."""
import json
import tempfile
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from sse_starlette.sse import EventSourceResponse  # add 'sse-starlette' to requirements
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.schemas import AgentRequest, IngestReport, TraceStep
from app.tracing import TraceRecorder

app = FastAPI(title="Agentic RAG – Finance")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
recorder = TraceRecorder()


@lru_cache(maxsize=1)
def _runner():
    from app.agent import AgentRunner
    return AgentRunner()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config")
def config():
    return {"multi_agent_available": settings.enable_multi_agent,
            "max_iterations": min(settings.max_iterations, 6)}


@app.post("/ingest", response_model=IngestReport)
async def ingest(files: list[UploadFile] = File(...)):
    from app.ingestion import ingest_files
    with tempfile.TemporaryDirectory(prefix="rag-ingest-") as tmp_dir:
        root = Path(tmp_dir)
        paths = []
        for index, upload in enumerate(files):
            name = Path(upload.filename or f"upload-{index}").name
            destination = root / str(index) / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(await upload.read())
            paths.append(str(destination))
        return await run_in_threadpool(ingest_files, paths)


@app.post("/chat")
async def chat(req: AgentRequest):
    if not req.question.strip():
        raise HTTPException(422, detail={"code": "empty_question", "message": "Question must not be empty."})
    if req.mode == "multi" and not settings.enable_multi_agent:
        raise HTTPException(
            422,
            detail={"code": "multi_agent_disabled",
                    "message": "Multi-agent placeholder mode is disabled by configuration."},
        )
    iteration_limit = min(settings.max_iterations, 6)
    if req.max_iterations is not None and not 1 <= req.max_iterations <= iteration_limit:
        raise HTTPException(
            422,
            detail={"code": "invalid_max_iterations",
                    "message": f"max_iterations must be between 1 and {iteration_limit}."},
        )
    effective_req = req.model_copy(
        update={"max_iterations": req.max_iterations or iteration_limit}
    )
    tid = uuid.uuid4().hex[:12]

    def events():
        steps: list[TraceStep] = []
        try:
            if req.mode == "multi":
                from app.multiagent.supervisor import Supervisor
                gen = Supervisor(_runner()).stream(effective_req, tid)
            else:
                gen = _runner().stream(effective_req, tid)
            for st in gen:
                steps.append(st)
                event = "answer" if st.type == "final" else "error" if st.type == "error" else "step"
                yield {"event": event, "data": st.model_dump_json()}
        except Exception as exc:
            error = TraceStep(trace_id=tid, idx=len(steps), type="error", content=str(exc))
            steps.append(error)
            yield {"event": "error", "data": error.model_dump_json()}
        finally:
            recorder.save(tid, req.question, steps)
        yield {"event": "done", "data": json.dumps({"trace_id": tid})}

    return EventSourceResponse(events())


@app.get("/traces")
def traces():
    return recorder.list()


@app.get("/traces/{trace_id}/export")
def export(trace_id: str, fmt: Literal["json", "csv"] = Query(default="json")):
    try:
        body = recorder.export(trace_id, fmt)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "trace not found")
    return PlainTextResponse(body, media_type="text/csv" if fmt == "csv" else "application/json")


@app.get("/stats")
def stats():
    from app.vectorstore import get_store
    return {**recorder.stats(), **get_store().stats()}
