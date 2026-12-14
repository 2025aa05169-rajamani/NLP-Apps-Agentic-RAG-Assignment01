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
    used: list         # tools already called
    last_low: bool     # last vector_search was low confidence
    cites: list        # "[source:page]" strings seen in retrieved chunks


def _parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


_MATH_RE = re.compile(r"\d+\s*(%|[-+*/])\s*\d+|\b(calculate|growth|ratio|percent|p/e|margin|difference)\b", re.I)


def compact_scratch(scratch: list, budget: int) -> list:
    """Context budget manager: keep latest 2 observations intact, shrink older ones."""
    out = [dict(m) for m in scratch]
    obs_idx = [i for i, m in enumerate(out) if m["content"].startswith("Observation:")]
    for i in obs_idx[:-2]:
        out[i]["content"] = out[i]["content"][:300] + " …[truncated]"
    total = sum(len(m["content"]) for m in out)
    for i in obs_idx:  # still too long: shrink further, oldest first
        if total <= budget:
            break
        cut = max(0, len(out[i]["content"]) - 600)
        out[i]["content"] = out[i]["content"][:600] + " …[truncated]"
        total -= cut
    return out


def heuristic_route(s: dict, tools) -> dict:
    """Deterministic fallback when the LLM output is unusable."""
    used, q = s.get("used", []), s["question"]
    if "vector_search" not in used and "vector_search" in tools:
        return {"thought": "Heuristic: search local documents first.", "action": "vector_search",
                "action_input": {"query": q}}
    if s.get("last_low") and "web_search" not in used and "web_search" in tools:
        return {"thought": "Heuristic: low retrieval score, falling back to web.",
                "action": "web_search", "action_input": {"query": q}}
    return {}


def _with_citations(answer: str, cites: list) -> str:
    """Verification pass: ensure the answer carries [source:page] citations."""
    if re.search(r"\[[^\[\]]+:[^\[\]]+\]", answer) or not cites:
        return answer
    return answer + "\n\nSources: " + " ".join(dict.fromkeys(cites[:4]))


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
        tool_desc = "\n".join(f"- {t.name}: {t.description}" for t in self.tools.values())
        msgs = [{"role": "system", "content": SYSTEM.format(tools=tool_desc)},
                {"role": "user", "content": s["question"]}] + \
            compact_scratch(s["scratch"], settings.context_budget_chars)
        d: dict = {}
        for attempt in range(settings.parse_retries + 1):
            d = _parse(self.llm.generate(msgs, max_new_tokens=400))
            if "final_answer" in d or d.get("action") in self.tools:
                break
            msgs = msgs + [{"role": "user", "content": "Invalid. Reply with ONLY valid JSON in the required format."}]
        else:
            d = heuristic_route(s, self.tools) or d
        # deterministic overrides: low retrieval -> web; math question never searched -> hint
        if (s.get("last_low") and "web_search" not in s.get("used", []) and "web_search" in self.tools
                and d.get("action") == "vector_search"):
            d = {"thought": "Low retrieval score; using web fallback.", "action": "web_search",
                 "action_input": {"query": s["question"]}}
        ms = (time.time() - t0) * 1000
        steps = [("thought", d.get("thought", ""), None, ms)]
        out: State = {"iteration": s["iteration"] + 1, "pending": d}
        if "final_answer" in d:
            out["final"] = _with_citations(str(d["final_answer"]), s.get("cites", []))
        elif d.get("action") not in self.tools:
            last_obs = next((m["content"] for m in reversed(s["scratch"])
                             if m["content"].startswith("Observation:")), "")
            out["final"] = _with_citations(
                "I could not determine a valid next action."
                + (f" Best available information:\n{last_obs[:600]}" if last_obs else ""),
                s.get("cites", []))
        else:
            steps.append(("action", json.dumps(d.get("action_input", {})), d["action"], 0))
        out["steps"] = steps
        return out

    def _call_tool(self, name: str, args: dict):
        """Run a tool with a per-tool timeout."""
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FTimeout
        ex = ThreadPoolExecutor(max_workers=1)
        fut = ex.submit(self.tools[name].run, **args)
        try:
            return fut.result(timeout=settings.tool_timeout_s)
        except FTimeout:
            raise TimeoutError(f"{name} timed out after {settings.tool_timeout_s}s")
        finally:
            ex.shutdown(wait=False)

    def _act(self, s: State) -> State:
        d = s["pending"]
        t0 = time.time()
        args = dict(d.get("action_input") or {})
        if d["action"] == "vector_search" and s.get("file_types") and "file_types" not in args:
            args["file_types"] = s["file_types"]
        try:
            res = self._call_tool(d["action"], args)
        except Exception as e:  # tool errors/timeouts become observations
            from app.schemas import ToolResult
            res = ToolResult(ok=False, output=f"ERROR: {e}")
        ms = (time.time() - t0) * 1000
        obs = res.output[:6000]
        if res.low_confidence:
            obs += "\n(Low retrieval confidence: consider web_search.)"
        cites = list(s.get("cites", [])) + [f"[{c.source}:{c.page}]" for c in res.chunks]
        scratch = s["scratch"] + [
            {"role": "assistant", "content": json.dumps(d)},
            {"role": "user", "content": f"Observation: {obs}"}]
        return {"scratch": scratch, "used": list(s.get("used", [])) + [d["action"]],
                "last_low": bool(res.low_confidence) if d["action"] == "vector_search" else s.get("last_low", False),
                "cites": cites, "steps": [("observation", obs, d["action"], ms, res.chunks)]}

    def _force_finish(self, s: State) -> State:
        msgs = compact_scratch(s["scratch"], settings.context_budget_chars)
        msgs = msgs + [{"role": "user", "content":
                        "Iteration limit reached. Give the best final answer now with citations."}]
        ans = self.llm.generate([{"role": "system", "content": "Answer concisely with [source:page] citations."},
                                 {"role": "user", "content": s["question"]}] + msgs[-6:])
        return {"final": _with_citations(ans, s.get("cites", [])) + "\n\n(Note: iteration limit reached.)",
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
