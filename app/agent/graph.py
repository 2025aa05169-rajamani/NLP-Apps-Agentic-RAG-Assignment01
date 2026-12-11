"""LangGraph ReAct agent. Owner: Dev B."""
import json
import re
import time
import uuid
from typing import Iterator, TypedDict

from langgraph.graph import END, StateGraph

from app.config import settings
from app.schemas import AgentRequest, TraceStep
from app.tools import build_tools

SYSTEM = """You are a finance research agent. Decide the next step and reply with ONLY JSON.
Tools:
{tools}
Format: {{"thought": str, "action": tool_name, "action_input": {{...}}}}
or, when done: {{"thought": str, "final_answer": str}} citing sources as [source:page].
Rules: prefer local documents; use calculator for any math; web_search only if local docs are insufficient."""


class State(TypedDict, total=False):
    question: str
    file_types: list
    scratch: list      # [{'role','content'}]
    pending: dict      # parsed LLM decision
    iteration: int
    max_iter: int
    final: str
    steps: list        # steps emitted by the latest node (streamed then cleared)


def _parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


class AgentRunner:
    def __init__(self, llm=None, tools=None):
        if llm is None:
            from app.llm import get_llm
            llm = get_llm()
        self.llm = llm
        self.tools = tools or build_tools(llm)
        self.graph = self._build()

    # ---- nodes ------------------------------------------------------------
    def _reason(self, s: State) -> State:
        t0 = time.time()
        # TODO(Dev B): context budget manager - compact old observations here.
        tool_desc = "\n".join(f"- {t.name}: {t.description}" for t in self.tools.values())
        msgs = [{"role": "system", "content": SYSTEM.format(tools=tool_desc)},
                {"role": "user", "content": s["question"]}] + s["scratch"]
        d = _parse(self.llm.generate(msgs, max_new_tokens=400))
        ms = (time.time() - t0) * 1000
        steps = [("thought", d.get("thought", ""), None, ms)]
        out: State = {"iteration": s["iteration"] + 1, "pending": d}
        if "final_answer" in d:
            out["final"] = d["final_answer"]
        elif d.get("action") not in self.tools:
            # TODO(Dev B): heuristic router fallback instead of giving up
            out["final"] = d.get("final_answer") or "I could not determine a valid next action."
        else:
            steps.append(("action", json.dumps(d.get("action_input", {})), d["action"], 0))
        out["steps"] = steps
        return out

    def _act(self, s: State) -> State:
        d = s["pending"]
        t0 = time.time()
        args = dict(d.get("action_input", {}))
        if d["action"] == "vector_search" and s.get("file_types") and "file_types" not in args:
            args["file_types"] = s["file_types"]
        try:
            res = self.tools[d["action"]].run(**args)
        except Exception as e:  # tool errors become observations
            from app.schemas import ToolResult
            res = ToolResult(ok=False, output=f"ERROR: {e}")
        ms = (time.time() - t0) * 1000
        obs = res.output[:6000]
        scratch = s["scratch"] + [
            {"role": "assistant", "content": json.dumps(d)},
            {"role": "user", "content": f"Observation: {obs}"}]
        return {"scratch": scratch, "steps": [("observation", obs, d["action"], ms, res.chunks)]}

    def _force_finish(self, s: State) -> State:
        msgs = s["scratch"] + [{"role": "user", "content":
                                "Iteration limit reached. Give the best final answer now with citations."}]
        ans = self.llm.generate([{"role": "system", "content": "Answer concisely with citations."},
                                 {"role": "user", "content": s["question"]}] + msgs[-6:])
        return {"final": ans + "\n\n(Note: iteration limit reached.)",
                "steps": [("error", "max_iterations reached", None, 0)]}

    def _route(self, s: State) -> str:
        if s.get("final"):
            return "end"
        if s["iteration"] >= s["max_iter"]:
            return "force"
        return "act"

    def _build(self):
        g = StateGraph(State)
        g.add_node("reason", self._reason)
        g.add_node("act", self._act)
        g.add_node("force", self._force_finish)
        g.set_entry_point("reason")
        g.add_conditional_edges("reason", self._route, {"act": "act", "end": END, "force": "force"})
        g.add_edge("act", "reason")
        g.add_edge("force", END)
        return g.compile()

    # ---- public -----------------------------------------------------------
    def stream(self, req: AgentRequest, trace_id: str | None = None) -> Iterator[TraceStep]:
        tid = trace_id or uuid.uuid4().hex[:12]
        init: State = {"question": req.question,
                       "file_types": [f.value for f in req.file_types] if req.file_types else None,
                       "scratch": [], "iteration": 0,
                       "max_iter": req.max_iterations or settings.max_iterations}
        idx = 0
        final = ""
        try:
            for update in self.graph.stream(init, stream_mode="updates"):
                for _, delta in update.items():
                    for st in delta.get("steps", []):
                        typ, content, tool, ms, *rest = st
                        yield TraceStep(trace_id=tid, idx=idx, type=typ, tool=tool, content=content,
                                        latency_ms=ms, chunks=rest[0] if rest else [])
                        idx += 1
                    final = delta.get("final", final)
        except Exception as e:
            yield TraceStep(trace_id=tid, idx=idx, type="error", content=str(e))
            return
        yield TraceStep(trace_id=tid, idx=idx, type="final", content=final)
