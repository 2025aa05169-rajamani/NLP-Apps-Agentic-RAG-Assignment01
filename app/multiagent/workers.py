"""Worker agent placeholders."""
from typing import Iterator

from app.schemas import AgentRequest, TraceStep


class RetrieverAgent:
    def __init__(self, runner):
        self.runner = runner

    def run(self, req: AgentRequest, trace_id: str) -> Iterator[TraceStep]:
        yield from self.runner.stream(req, trace_id)  # TODO: restrict to retrieval tools


class FactCheckerAgent:
    def check(self, answer: str, chunks: list) -> dict:
        # TODO: verify numbers (calculator) and claims; return supported|unsupported|conflict
        return {"verdict": "supported", "evidence": []}


class SynthesizerAgent:
    def write(self, question: str, verified_facts: list) -> str:
        # TODO: compose final cited answer
        raise NotImplementedError
