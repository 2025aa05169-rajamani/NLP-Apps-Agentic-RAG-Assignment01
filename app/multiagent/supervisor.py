"""Supervisor-worker placeholder. See design.md section 10.1."""
from typing import Iterator

from app.multiagent.hitl import HITLGate
from app.multiagent.workers import FactCheckerAgent, RetrieverAgent, SynthesizerAgent
from app.schemas import AgentRequest, TraceStep


class Supervisor:
    def __init__(self, single_agent_runner):
        self.retriever = RetrieverAgent(single_agent_runner)
        self.checker = FactCheckerAgent()
        self.synth = SynthesizerAgent()
        self.hitl = HITLGate()

    def stream(self, req: AgentRequest, trace_id: str) -> Iterator[TraceStep]:
        yield TraceStep(trace_id=trace_id, idx=0, type="thought",
                        content="[PLACEHOLDER] Supervisor delegating to Retriever -> FactChecker -> Synthesizer")
        # TODO(Task B): real routing, retries (max 2), LangGraph interrupt for HITL.
        # Placeholder: delegate to the single agent unchanged.
        yield from self.retriever.run(req, trace_id)
