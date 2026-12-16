import json
import re

from app.schemas import ToolResult
from app.tools.base import Tool


class QueryDecomposer(Tool):
    name = "decompose_query"
    description = 'Split a complex question into sub-questions. Input: {"question": str}'

    def __init__(self, llm=None):
        self.llm = llm

    def run(self, question: str, **_) -> ToolResult:
        if self.llm is None:
            return ToolResult(ok=False, output="ERROR: query decomposer requires an LLM.")
        msgs = [
            {"role": "system", "content": "Return ONLY a JSON list of 2-4 short, self-contained sub-questions."},
            {"role": "user", "content": question},
        ]
        raw = self.llm.generate(msgs, max_new_tokens=200)
        m = re.search(r"\[.*\]", raw, re.S)
        try:
            parsed = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError:
            parsed = []
        subs = [item.strip() for item in parsed if isinstance(item, str) and item.strip()] \
            if isinstance(parsed, list) else []
        if not 2 <= len(subs) <= 4:
            subs = [question]
        return ToolResult(output="\n".join(f"{i+1}. {s}" for i, s in enumerate(subs)),
                          data={"sub_questions": subs})
