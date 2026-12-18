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
Rules: prefer local documents; use calculator for any math; web_search only if local docs are insufficient.
For a question that compares two or more companies or periods, call decompose_query first."""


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
    seen_chunks: list  # chunk ids already shown to the model
    last_low: bool     # last vector_search was low confidence
    cites: list        # "[source:page]" strings seen in retrieved chunks
    subqs: list        # sub-questions returned by decompose_query
    calls: list        # 'tool|args' of every tool call made, to stop repeats


def _parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        parsed = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


_EXPRESSION_RE = re.compile(r"(?<![\w.])[\d,.\s()+\-*/%]{3,}(?![\w.])")
_TIME_SENSITIVE_RE = re.compile(r"\b(latest|today|currently|current|most recent|right now)\b", re.I)
_COMPARE_RE = re.compile(r"\b(compare|comparison|versus|vs\.?|both|each)\b", re.I)
_LIVE_RE = re.compile(r"\b(latest|today|right now|share price|stock price)\b", re.I)
_COMPOUND_RE = re.compile(
    r"\b(compare|comparison|versus|vs\.?|both|each|and|as well as)\b|[?].*[?]|;",
    re.I,
)


def compact_scratch(scratch: list, budget: int) -> list:
    """Context budget manager: keep latest 2 observations intact, shrink older ones."""
    out = [dict(m) for m in scratch]
    obs_idx = [i for i, m in enumerate(out) if m["content"].startswith("Observation:")]
    for i in obs_idx[:-2]:
        summary = " ".join(out[i]["content"].split())
        out[i]["content"] = "Observation summary: " + summary[:260] + " …[compacted]"
    total = sum(len(m["content"]) for m in out)
    for i in obs_idx:  # still too long: shrink further, oldest first
        if total <= budget:
            break
        cut = max(0, len(out[i]["content"]) - 600)
        out[i]["content"] = out[i]["content"][:600] + " …[truncated]"
        total -= cut
    return out


def _expression_from_question(question: str) -> str | None:
    percent_of = re.search(
        r"(\d[\d,]*(?:\.\d+)?)\s*%\s*(?:of|times)\s*\$?(\d[\d,]*(?:\.\d+)?)",
        question,
        re.I,
    )
    if percent_of:
        return f"({percent_of.group(1).replace(',', '')}/100)*{percent_of.group(2).replace(',', '')}"

    ratio = re.search(
        r"\b(?:ratio|p/e(?:\s+ratio)?)\b.{0,40}?\b(?:of|is|equals?)\s+"
        r"\$?([\d,]+(?:\.\d+)?)\s+(?:to|and)\s+\$?([\d,]+(?:\.\d+)?)",
        question,
        re.I,
    )
    if ratio:
        numerator, denominator = (value.replace(",", "") for value in ratio.groups())
        return f"{numerator}/{denominator}"

    growth = re.search(
        r"\b(?:growth|increase|change|difference|percent(?:age)? change)\b"
        r".{0,40}?\bfrom\s+\$?([\d,]+(?:\.\d+)?)\s+to\s+\$?([\d,]+(?:\.\d+)?)",
        question,
        re.I,
    )
    if growth:
        old, new = (value.replace(",", "") for value in growth.groups())
        return f"(({new}-{old})/{old})*100"

    for match in _EXPRESSION_RE.finditer(question):
        candidate = match.group().replace(",", "").strip()
        if not re.search(r"\d", candidate) or not re.search(r"[+\-*/%]", candidate):
            continue
        if any(character.isalpha() for character in candidate):
            continue
        return candidate
    return None


def _file_type_hints(question: str, selected: list | None) -> list[str] | None:
    if selected:
        return list(dict.fromkeys(getattr(item, "value", item) for item in selected))
    q = question.lower()
    if re.search(r"\b(pdf|10-k|10-q)\b", q):
        return ["pdf_long", "pdf_short"]
    if re.search(r"\b(image|picture|screenshot|chart|photo)\b", q):
        return ["image"]
    if re.search(r"\b(txt|text file|faq|article|notes)\b", q):
        return ["txt"]
    return None


def heuristic_route(s: dict, tools) -> dict:
    """Choose a deterministic tool when the model response cannot be parsed."""
    used, q = set(s.get("used", [])), s["question"]
    if s.get("last_low") and "web_search" not in used and "web_search" in tools:
        return {"thought": "Heuristic: low retrieval score, falling back to web.",
                "action": "web_search", "action_input": {"query": q}}
    if _TIME_SENSITIVE_RE.search(q) and "web_search" not in used and "web_search" in tools:
        return {"thought": "Heuristic: time-sensitive question requires current web results.",
                "action": "web_search", "action_input": {"query": q}}
    if _COMPOUND_RE.search(q) and "decompose_query" not in used and "decompose_query" in tools:
        return {"thought": "Heuristic: split the compound question into sub-questions.",
                "action": "decompose_query", "action_input": {"question": q}}
    expression = _expression_from_question(q)
    if expression and "calculator" not in used and "calculator" in tools:
        return {"thought": "Heuristic: evaluate the arithmetic expression safely.",
                "action": "calculator", "action_input": {"expression": expression}}
    if "vector_search" not in used and "vector_search" in tools:
        args = {"query": q}
        file_types = _file_type_hints(q, s.get("file_types"))
        if file_types:
            args["file_types"] = file_types
        return {"thought": "Heuristic: search local documents first.",
                "action": "vector_search", "action_input": args}
    return {}


def _with_citations(answer: str, cites: list) -> str:
    """Keep only citations that match a retrieved source and append verified sources."""
    verified = list(dict.fromkeys(cites))
    allowed = set(verified)
    pattern = re.compile(r"\[([^\[\]]+)\]")
    removed = False

    def check(match: re.Match) -> str:
        nonlocal removed
        citation = match.group(0)
        if ":" in match.group(1) and citation not in allowed:
            removed = True
            return ""
        return citation

    answer = pattern.sub(check, answer).strip()
    has_verified_citation = any(citation in answer for citation in verified)
    if not has_verified_citation and verified:
        answer = f"{answer}\n\nSources: {' '.join(verified[:4])}".strip()
    if removed:
        answer = f"{answer}\n\n(Note: unverified citations were removed.)".strip()
    return answer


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
        valid = False
        for _ in range(settings.parse_retries + 1):
            d = _parse(self.llm.generate(msgs, max_new_tokens=400))
            valid = (
                (isinstance(d.get("final_answer"), str) and bool(d["final_answer"].strip()))
                or (isinstance(d.get("action"), str) and d.get("action") in self.tools
                    and isinstance(d.get("action_input", {}), dict))
            )
            if valid:
                break
            msgs = msgs + [{"role": "user", "content": "Invalid. Reply with ONLY valid JSON in the required format."}]
        if not valid:
            d = heuristic_route(s, self.tools) or d
        d = self._routing_rules(s, d)
        # A low-confidence local search should not be repeated when web search is available.
        if (s.get("last_low") and "web_search" not in s.get("used", []) and "web_search" in self.tools
                and d.get("action") == "vector_search" and not d.get("forced")):
            d = {"thought": "Low retrieval score; using web fallback.", "action": "web_search",
                 "action_input": {"query": s["question"]}}
        if d.get("action") and self._call_key(d) in s.get("calls", []):
            d = {"thought": "Routing rule: this exact tool call was already made; answer from the results so far.",
                 "final_answer": self._answer_now(s)}
        ms = (time.time() - t0) * 1000
        steps = [("thought", d.get("thought", ""), None, ms)]
        out: State = {"pending": d}
        if isinstance(d.get("final_answer"), str) and d["final_answer"].strip():
            out["final"] = _with_citations(d["final_answer"], s.get("cites", []))
        elif not isinstance(d.get("action"), str) or d["action"] not in self.tools:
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

    @staticmethod
    def _last_number(s: State):
        obs = next((m["content"] for m in reversed(s.get("scratch", []))
                    if m["content"].startswith("Observation:")), "")
        try:
            return float(obs.split("Observation:", 1)[1].split()[0])
        except (IndexError, ValueError):
            return None

    @staticmethod
    def _call_key(d: dict) -> str:
        return f"{d.get('action')}|{json.dumps(d.get('action_input') or {}, sort_keys=True)}"

    def _answer_now(self, s: State) -> str:
        """Write the final answer from the observations gathered so far."""
        obs = [m["content"] for m in compact_scratch(s["scratch"], settings.context_budget_chars)
               if m["content"].startswith(("Observation", "Observation summary"))][-3:]
        msgs = [{"role": "system", "content": "Answer the question in 1-3 sentences using only the observations. "
                 "Copy numbers exactly as written and cite sources as [source:page]."},
                {"role": "user", "content": f"Question: {s['question']}\n\n" + "\n\n".join(obs)}]
        return self.llm.generate(msgs, max_new_tokens=300).strip() or "No answer could be formed from the results."

    def _routing_rules(self, s: State, d: dict) -> dict:
        """Deterministic routing the small model tends to skip (shown in the trace)."""
        used, q = s.get("used", []), s["question"]
        if d.get("final_answer") and used and set(used) == {"calculator"} and _expression_from_question(q):
            value = self._last_number(s)
            if value is not None:
                unit = "%" if re.search(r"percent|%", q, re.I) else ""
                return {"thought": "Routing rule: calculation question, answer with the calculator result.",
                        "final_answer": f"{value:,.2f}{unit} (computed with the calculator tool)."}
        subqs = s.get("subqs") or []
        if subqs and "decompose_query" in used and "vector_search" in self.tools:
            done = used[used.index("decompose_query") + 1:].count("vector_search")
            if done < len(subqs):
                sq = subqs[done]
                args = {"query": sq}
                file_types = _file_type_hints(sq, s.get("file_types"))
                if file_types:
                    args["file_types"] = file_types
                return {"thought": f"Routing rule: search the documents for sub-question {done + 1}: {sq}",
                        "action": "vector_search", "action_input": args, "forced": True}
        if not used and _COMPARE_RE.search(q) and "decompose_query" in self.tools:
            return {"thought": "Routing rule: comparison question, split it into sub-questions first.",
                    "action": "decompose_query", "action_input": {"question": q}}
        if (_LIVE_RE.search(q) and "web_search" in self.tools and "web_search" not in used
                and d.get("action") != "web_search"):
            return {"thought": "Routing rule: asks for live data; local reports are quarterly, so search the web.",
                    "action": "web_search", "action_input": {"query": q}}
        if (d.get("action") == "web_search" and "vector_search" not in used
                and not _LIVE_RE.search(q) and "vector_search" in self.tools):
            args = {"query": q}
            file_types = _file_type_hints(q, s.get("file_types"))
            if file_types:
                args["file_types"] = file_types
            return {"thought": "Routing rule: search the local documents before the web.",
                    "action": "vector_search", "action_input": args}
        return d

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
        if d["action"] == "vector_search" and s.get("file_types"):  # the user's filter always wins
            args["file_types"] = s["file_types"]
        try:
            res = self._call_tool(d["action"], args)
        except Exception as e:  # tool errors/timeouts become observations
            from app.schemas import ToolResult
            res = ToolResult(ok=False, output=f"ERROR: {e}")
        ms = (time.time() - t0) * 1000
        chunks = res.chunks
        seen_chunks = set(s.get("seen_chunks", []))
        if d["action"] == "vector_search":
            chunks = [chunk for chunk in chunks if chunk.chunk_id not in seen_chunks]
            if len(chunks) != len(res.chunks):
                obs = "\n".join(
                    f"[{chunk.source}:{chunk.page}] (score={chunk.score:.2f}) {chunk.text[:settings.obs_chunk_chars]}"
                    for chunk in chunks
                ) or "No new results; matching chunks were already seen."
            else:
                obs = res.output
        else:
            obs = res.output
        obs = obs[:6000]
        if res.low_confidence:
            obs += "\n(Low retrieval confidence: consider web_search.)"
        cites = list(s.get("cites", [])) + [f"[{c.source}:{c.page}]" for c in chunks]
        scratch = s["scratch"] + [
            {"role": "assistant", "content": json.dumps(d)},
            {"role": "user", "content": f"Observation: {obs}"}]
        subqs = list(s.get("subqs") or [])
        if d["action"] == "decompose_query" and res.ok:
            subqs = list(res.data.get("sub_questions") or [])
        calls = list(s.get("calls", [])) + [self._call_key(d)]
        return {"scratch": scratch, "iteration": s["iteration"] + 1, "subqs": subqs, "calls": calls,
                "used": list(s.get("used", [])) + [d["action"]],
                "last_low": bool(res.low_confidence) if d["action"] == "vector_search" else s.get("last_low", False),
                "cites": cites,
                "seen_chunks": list(seen_chunks | {chunk.chunk_id for chunk in chunks}),
                "steps": [("observation", obs, d["action"], ms, chunks)]}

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
                       "max_iter": min(req.max_iterations or settings.max_iterations, 6)}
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
