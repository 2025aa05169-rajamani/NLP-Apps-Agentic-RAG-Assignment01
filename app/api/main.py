"""FastAPI app. Owner: Dev C."""
import json
import tempfile
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from sse_starlette.sse import EventSourceResponse  # add 'sse-starlette' to requirements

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
            "max_iterations": settings.max_iterations}


@app.post("/ingest", response_model=IngestReport)
async def ingest(files: list[UploadFile] = File(...)):
    from app.ingestion import ingest_files
    tmp = Path(tempfile.mkdtemp())
    paths = []
    for f in files:
        p = tmp / Path(f.filename).name
        p.write_bytes(await f.read())
        paths.append(str(p))
    return ingest_files(paths)


@app.post("/chat")
async def chat(req: AgentRequest):
    tid = uuid.uuid4().hex[:12]

    def events():
        steps: list[TraceStep] = []
        if req.mode == "multi":
            from app.multiagent.supervisor import Supervisor
            gen = Supervisor(_runner()).stream(req, tid)
        else:
            gen = _runner().stream(req, tid)
        for st in gen:
            steps.append(st)
            yield {"event": "answer" if st.type == "final" else "step", "data": st.model_dump_json()}
        recorder.save(tid, req.question, steps)
        yield {"event": "done", "data": json.dumps({"trace_id": tid})}

    return EventSourceResponse(events())


@app.get("/traces")
def traces():
    return recorder.list()


@app.get("/traces/{trace_id}/export")
def export(trace_id: str, fmt: str = "json"):
    try:
        body = recorder.export(trace_id, fmt)
    except FileNotFoundError:
        raise HTTPException(404, "trace not found")
    return PlainTextResponse(body, media_type="text/csv" if fmt == "csv" else "application/json")


@app.get("/stats")
def stats():
    from app.vectorstore import get_store
    return {**recorder.stats(), **get_store().stats()}
