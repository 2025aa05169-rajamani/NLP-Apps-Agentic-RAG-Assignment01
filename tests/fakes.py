"""Mocks so each dev can work independently."""
from app.llm.base import LLM
from app.schemas import FileType, RetrievedChunk


class FakeLLM(LLM):
    def __init__(self, replies: list[str]):
        self.replies = list(replies)

    def generate(self, messages, max_new_tokens=512, temperature=0.1) -> str:
        return self.replies.pop(0) if self.replies else '{"thought":"done","final_answer":"ok"}'


class FakeStore:
    def search(self, query, k=4, file_types=None, filters=None):
        return [RetrievedChunk(chunk_id="1", text="Revenue was $120 million.", source="faq.txt",
                               file_type=FileType.TXT, score=0.8)]

    def stats(self):
        return {"total_chunks": 1}
