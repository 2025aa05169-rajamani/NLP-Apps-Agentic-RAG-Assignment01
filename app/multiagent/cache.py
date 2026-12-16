"""Cost/latency placeholders. See design.md section 10.3."""
import json
import time
from collections import OrderedDict


class ToolCache:
    def __init__(self, ttl: int = 600, maxsize: int = 256):
        if ttl <= 0 or maxsize <= 0:
            raise ValueError("ttl and maxsize must be positive")
        self.ttl, self.maxsize = ttl, maxsize
        self._d = OrderedDict()

    def get(self, key):
        v = self._d.get(key)
        if v is None:
            return None
        if time.monotonic() - v[0] >= self.ttl:
            del self._d[key]
            return None
        self._d.move_to_end(key)
        return v[1]

    def put(self, key, value):
        self._d[key] = (time.monotonic(), value)
        self._d.move_to_end(key)
        while len(self._d) > self.maxsize:
            self._d.popitem(last=False)

    @staticmethod
    def make_key(tool: str, args: dict) -> str:
        normalized = json.dumps(args, sort_keys=True, separators=(",", ":"), default=str)
        return f"{tool}:{normalized}"


class SemanticCache:
    """TODO: embed query, return cached answer if cosine >= 0.92; invalidate on ingest."""
    def lookup(self, query: str):
        return None

    def store(self, query: str, answer: str):
        pass


def pick_model(question: str) -> str:
    """TODO: route simple queries to a smaller model."""
    return "default"
