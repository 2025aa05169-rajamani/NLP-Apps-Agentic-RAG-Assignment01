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
        msgs = [
            {"role": "system", "content": "Return ONLY a JSON list of 2-4 short, self-contained sub-questions."},
            {"role": "user", "content": question},
        ]
        raw = self.llm.generate(msgs, max_new_tokens=200)
        m = re.search(r"\[.*\]", raw, re.S)
        try:
            subs = json.loads(m.group(0)) if m else [question]
        except json.JSONDecodeError:
            subs = [question]
        return ToolResult(output="\n".join(f"{i+1}. {s}" for i, s in enumerate(subs)),
                          data={"sub_questions": subs})
