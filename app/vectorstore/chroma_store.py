"""Chroma-backed store. Owner: Dev A."""
import threading
from typing import Optional

import chromadb
import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.schemas import Chunk, FileType, RetrievedChunk

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def _doc_class(c: Chunk) -> str:
    if c.file_type == FileType.IMAGE:
        return f"image_{c.extra.get('kind', 'ocr')}"
    return {"pdf_long": "report", "pdf_short": "reference", "txt": "notes"}[c.file_type.value]


class ChromaStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.chroma_dir)
        self.col = self.client.get_or_create_collection("finance", metadata={"hnsw:space": "cosine"})
        self.embedder = SentenceTransformer(settings.embed_model)

    def add_chunks(self, chunks: list[Chunk]) -> int:
        if not chunks:
            return 0
        embs = self.embedder.encode([c.text for c in chunks], normalize_embeddings=True).tolist()
        self.col.upsert(
            ids=[c.chunk_id for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=embs,
            metadatas=[{"source": c.source, "file_type": c.file_type.value, "page": c.page or -1,
                        "chunk_id": c.chunk_id, "doc_class": _doc_class(c)}
                       for c in chunks],
        )
        return len(chunks)

    def search(self, query: str, k: int = 4, file_types: Optional[list[FileType]] = None,
               filters: Optional[dict] = None, mmr_lambda: float = 0.5,
               threshold: Optional[float] = None) -> list[RetrievedChunk]:
        """Fetch 3*k candidates, drop below-threshold, MMR rerank, dedupe by text."""
        if not query.strip():
            return []
        if k < 1:
            raise ValueError("k must be at least 1")
        if not 0 <= mmr_lambda <= 1:
            raise ValueError("mmr_lambda must be between 0 and 1")
        clauses = []
        if file_types:
            clauses.append({"file_type": {"$in": [f.value for f in file_types]}})
        for key, val in (filters or {}).items():
            clauses.append({key: val})
        where = None if not clauses else clauses[0] if len(clauses) == 1 else {"$and": clauses}
        n = self.col.count()
        if n == 0:
            return []
        thr = settings.sim_threshold if threshold is None else threshold
        q = self.embedder.encode([BGE_QUERY_PREFIX + query], normalize_embeddings=True)
        res = self.col.query(query_embeddings=q.tolist(), n_results=min(3 * k, n), where=where,
                             include=["documents", "metadatas", "distances", "embeddings"])
        ids = res["ids"][0]
        if not ids:
            return []
        embs = np.asarray(res["embeddings"][0])
        qv = q[0]
        sims = embs @ qv
        cand = [i for i in range(len(ids)) if sims[i] >= thr]
        # MMR selection
        selected: list[int] = []
        seen_text: set[str] = set()
        while cand and len(selected) < k:
            best, best_s = None, -1e9
            for i in cand:
                red = max((float(embs[i] @ embs[j]) for j in selected), default=0.0)
                s = mmr_lambda * float(sims[i]) - (1 - mmr_lambda) * red
                if s > best_s:
                    best, best_s = i, s
            cand.remove(best)
            key = " ".join(res["documents"][0][best].split())[:200]
            if key in seen_text:
                continue
            seen_text.add(key)
            selected.append(best)
        out = []
        for i in selected:
            m = res["metadatas"][0][i]
            out.append(RetrievedChunk(
                chunk_id=ids[i], text=res["documents"][0][i], source=m["source"],
                file_type=FileType(m["file_type"]), page=None if m["page"] < 0 else m["page"],
                extra={"doc_class": m.get("doc_class", "")}, score=float(sims[i])))
        return out

    def stats(self) -> dict:
        return {"total_chunks": self.col.count()}


_store: Optional[ChromaStore] = None
_store_lock = threading.Lock()


def get_store() -> ChromaStore:
    """Thread-safe singleton. Failed initialisation is not cached, so the next call retries."""
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = ChromaStore()
    return _store
