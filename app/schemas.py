"""Shared contracts. Frozen after Day 1 – change only via team-approved PR."""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class FileType(str, Enum):
    PDF_LONG = "pdf_long"
    PDF_SHORT = "pdf_short"
    TXT = "txt"
    IMAGE = "image"


class Chunk(BaseModel):
    chunk_id: str
    text: str
    source: str
    file_type: FileType
    page: Optional[int] = None
    extra: dict[str, Any] = Field(default_factory=dict)


class RetrievedChunk(Chunk):
    score: float = 0.0


class IngestReport(BaseModel):
    files_ok: list[str] = Field(default_factory=list)
    files_failed: dict[str, str] = Field(default_factory=dict)
    chunks_added: int = 0
    by_type: dict[str, int] = Field(default_factory=dict)


class ToolResult(BaseModel):
    ok: bool = True
    output: str = ""
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    low_confidence: bool = False


class AgentRequest(BaseModel):
    question: str
    file_types: Optional[list[FileType]] = None
    max_iterations: Optional[int] = None
    mode: Literal["single", "multi"] = "single"


StepType = Literal["thought", "action", "observation", "final", "error", "hitl"]


class TraceStep(BaseModel):
    trace_id: str
    idx: int
    type: StepType
    tool: Optional[str] = None
    content: str = ""
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    latency_ms: float = 0.0
    ts: float = Field(default_factory=time.time)
