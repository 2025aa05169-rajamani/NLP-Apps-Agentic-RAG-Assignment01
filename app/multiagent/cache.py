"""Cost/latency placeholders. See design.md section 10.3."""
import time


class ToolCache:
    def __init__(self, ttl: int = 600):
        self.ttl, self._d = ttl, {}

    def get(self, key):
        v = self._d.get(key)
        return v[1] if v and time.time() - v[0] < self.ttl else None

    def put(self, key, value):
        self._d[key] = (time.time(), value)


class SemanticCache:
    """TODO: embed query, return cached answer if cosine >= 0.92; invalidate on ingest."""
    def lookup(self, query: str):
        return None

    def store(self, query: str, answer: str):
        pass


def pick_model(question: str) -> str:
    """TODO: route simple queries to a smaller model."""
    return "default"
