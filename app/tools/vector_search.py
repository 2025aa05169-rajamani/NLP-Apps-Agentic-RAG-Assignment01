from app.config import settings
from app.schemas import FileType, ToolResult
from app.tools.base import Tool


class VectorSearch(Tool):
    name = "vector_search"
    description = ('Search local finance documents. Input: {"query": str, "file_types": '
                   '["pdf_long","pdf_short","txt","image"] (optional)}')

    def __init__(self, store=None):
        self._store = store

    @property
    def store(self):
        if self._store is None:
            from app.vectorstore import get_store
            self._store = get_store()
        return self._store

    def run(self, query: str, file_types: list[str] | None = None, **_) -> ToolResult:
        fts = [FileType(f) for f in file_types] if file_types else None
        hits = self.store.search(query, k=settings.top_k, file_types=fts)
        low = not hits or hits[0].score < settings.sim_threshold
        text = "\n".join(f"[{h.source}:{h.page}] (score={h.score:.2f}) {h.text[:settings.obs_chunk_chars]}" for h in hits)
        return ToolResult(output=text or "No results.", chunks=hits, low_confidence=low)
