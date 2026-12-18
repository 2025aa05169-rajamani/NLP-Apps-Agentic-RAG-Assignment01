import json
import re

from app.schemas import ToolResult
from app.tools.base import Tool


def _parse_list(raw: str) -> list[str]:
    """Accept a JSON list of strings or of {"question": ...} objects, or numbered/bulleted lines."""
    m = re.search(r"\[.*\]", raw, re.S)
    if m:
        try:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, list):
                out = []
                for item in parsed:
                    if isinstance(item, dict):
                        item = next((v for v in item.values() if isinstance(v, str)), "")
                    if isinstance(item, str) and item.strip():
                        out.append(item.strip())
                if out:
                    return out
        except json.JSONDecodeError:
            pass
    lines = [re.sub(r"^\s*(?:\d+[.)]|[-*\u2022])\s*", "", ln).strip() for ln in raw.splitlines()]
    return [ln for ln in lines if ln.endswith("?") and len(ln) > 8]


_SPLIT_RE = re.compile(r"^\s*(?:compare|comparison of)\s+(.+?)\s+(?:and|vs\.?|versus)\s+(.+?)$", re.I)


def _rule_split(question: str) -> list[str]:
    """'Compare A's and B's X.' -> ["What was A's X?", "What was B's X?"]."""
    m = _SPLIT_RE.match(question.strip().rstrip(".?"))
    if not m:
        return []
    left, right = m.group(1).strip(), m.group(2).strip()
    left_owner = re.match(r"^(.+?)'s?$", left)          # "Amazon's" (topic only on the right)
    right_parts = re.match(r"^(.+?'s?)\s+(.+)$", right)  # "Meta's Q3 2026 revenue"
    if left_owner and right_parts:
        topic = right_parts.group(2)
        return [f"What was {left} {topic}?", f"What was {right_parts.group(1)} {topic}?"]
    return [f"What was {left}?", f"What was {right}?"]


class QueryDecomposer(Tool):
    name = "decompose_query"
    description = 'Split a complex question into sub-questions. Input: {"question": str}'

    def __init__(self, llm=None):
        self.llm = llm

    def run(self, question: str, **_) -> ToolResult:
        subs = _rule_split(question)  # "Compare A and B" is split by a fixed rule
        if subs:
            return ToolResult(output="\n".join(f"{i+1}. {s}" for i, s in enumerate(subs)),
                              data={"sub_questions": subs})
        if self.llm is None:
            return ToolResult(ok=False, output="ERROR: query decomposer requires an LLM.")
        msgs = [
            {"role": "system", "content": "Return ONLY a JSON list of 2-4 short, self-contained sub-questions."},
            {"role": "user", "content": question},
        ]
        raw = self.llm.generate(msgs, max_new_tokens=200)
        subs = _parse_list(raw)
        if not 2 <= len(subs) <= 4:
            subs = _rule_split(question) or [question]
        return ToolResult(output="\n".join(f"{i+1}. {s}" for i, s in enumerate(subs)),
                          data={"sub_questions": subs})
