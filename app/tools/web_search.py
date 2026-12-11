from app.schemas import ToolResult
from app.tools.base import Tool


class WebSearch(Tool):
    name = "web_search"
    description = 'DuckDuckGo fallback when local docs lack the answer. Input: {"query": str}'

    def run(self, query: str, max_results: int = 3, **_) -> ToolResult:
        try:
            from duckduckgo_search import DDGS
            with DDGS() as d:
                res = list(d.text(query, max_results=max_results))
            out = "\n".join(f"[web:{r['href']}] {r['title']}: {r['body'][:300]}" for r in res)
            return ToolResult(output=out or "No web results.")
        except Exception as e:
            return ToolResult(ok=False, output=f"ERROR: web search failed: {e}")
