"""Chroma-backed store. Owner: Dev A."""
from functools import lru_cache
from typing import Optional

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.schemas import Chunk, FileType, RetrievedChunk

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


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
            metadatas=[{"source": c.source, "file_type": c.file_type.value, "page": c.page or -1}
                       for c in chunks],
        )
        return len(chunks)

    def search(self, query: str, k: int = 4, file_types: Optional[list[FileType]] = None,
               filters: Optional[dict] = None) -> list[RetrievedChunk]:
        # TODO(Dev A): fetch 3*k, MMR rerank, apply sim_threshold, dedupe.
        where = None
        if file_types:
            where = {"file_type": {"$in": [f.value for f in file_types]}}
        q = self.embedder.encode([BGE_QUERY_PREFIX + query], normalize_embeddings=True).tolist()
        res = self.col.query(query_embeddings=q, n_results=k, where=where)
        out = []
        for i, cid in enumerate(res["ids"][0]):
            m = res["metadatas"][0][i]
            out.append(RetrievedChunk(
                chunk_id=cid, text=res["documents"][0][i], source=m["source"],
                file_type=FileType(m["file_type"]), page=None if m["page"] < 0 else m["page"],
                score=1.0 - res["distances"][0][i]))
        return out

    def stats(self) -> dict:
        return {"total_chunks": self.col.count()}


@lru_cache(maxsize=1)
def get_store() -> ChromaStore:
    return ChromaStore()
