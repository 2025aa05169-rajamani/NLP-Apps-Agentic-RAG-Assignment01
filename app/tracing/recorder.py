"""Trace persistence, export and stats. Owner: Dev C."""
import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from app.config import settings
from app.schemas import TraceStep


class TraceRecorder:
    def __init__(self):
        self.dir = Path(settings.trace_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def save(self, trace_id: str, question: str, steps: list[TraceStep]) -> None:
        payload = {"trace_id": trace_id, "question": question,
                   "steps": [s.model_dump(mode="json") for s in steps]}
        (self.dir / f"{trace_id}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list(self) -> list[str]:
        return sorted(p.stem for p in self.dir.glob("*.json"))

    def load(self, trace_id: str) -> dict:
        return json.loads((self.dir / f"{trace_id}.json").read_text(encoding="utf-8"))

    def export(self, trace_id: str, fmt: str = "json") -> str:
        t = self.load(trace_id)
        if fmt == "json":
            return json.dumps(t, indent=2)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["trace_id", "idx", "type", "tool", "latency_ms", "content"])
        for s in t["steps"]:
            w.writerow([t["trace_id"], s["idx"], s["type"], s["tool"], round(s["latency_ms"], 1),
                        s["content"][:500]])
        return buf.getvalue()

    def stats(self) -> dict:
        usage, lat = Counter(), defaultdict(float)
        for tid in self.list():
            for s in self.load(tid)["steps"]:
                key = s["tool"] or s["type"]
                usage[key] += 1 if s["type"] == "action" or not s["tool"] else 0
                lat[key] += s["latency_ms"]
        return {"tool_usage": dict(usage), "latency_ms_by_step": dict(lat), "traces": len(self.list())}
