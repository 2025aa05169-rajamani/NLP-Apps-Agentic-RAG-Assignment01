"""Run the fixed lab test set and save every output under results/<BITS_ID>/.

Each team member runs the same tests on the same lab image, so the outputs are
comparable. Run from the repo root with the virtual environment active:

    python scripts/run_lab_tests.py --id 2025aa05019

Options:
    --skip-ingest   reuse the documents already stored in CHROMA_DIR
    --only Q04      run one test (repeatable: --only Q01 --only Q04)
    --force         re-run tests whose output already exists

A test whose trace file already exists is skipped, so the script can be
re-started after a lab timeout and it carries on where it stopped.
"""
import argparse
import csv
import json
import platform
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.schemas import AgentRequest, FileType  # noqa: E402

SUPPORTED = {".pdf", ".txt", ".png", ".jpg", ".jpeg"}
COMPARE_Q = "Compare Amazon's and Meta's Q3 2026 revenue."

# (test id, what it proves, question, file-type filter, max iterations, tool expected)
TESTS = [
    ("Q01", "Retriever with citations", "What were Alphabet's total revenues in Q3 2026?",
     None, 6, "vector_search"),
    ("Q02", "File-type filter: image", "What revenue did Infosys report for the quarter?",
     ["image"], 6, "vector_search"),
    ("Q03", "File-type filter: txt",
     "According to the text file, what were Alphabet's total revenues for the quarter "
     "ended June 30, 2026?", ["txt"], 6, "vector_search"),
    ("Q04", "Calculator tool", "What is the percentage change in revenue from 88.3 to 102.3?",
     None, 6, "calculator"),
    ("Q05", "Query decomposer", COMPARE_Q, None, 6, "decompose_query"),
    ("Q06", "Web fallback", "What is the latest share price of Infosys today?",
     None, 6, "web_search"),
    ("Q07", "Max-iteration limit (limit = 1)", COMPARE_Q, None, 1, None),
]

PACKAGES = ["torch", "transformers", "sentence-transformers", "chromadb", "langgraph",
            "langchain-core", "fastapi", "streamlit", "pdfplumber", "rapidocr-onnxruntime",
            "duckduckgo-search", "pydantic"]


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def run(cmd: list[str], timeout: int = 900) -> str:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return (p.stdout + p.stderr).strip()
    except Exception as exc:  # report, never stop the run
        return f"ERROR running {' '.join(cmd)}: {exc}"


def write_environment(out: Path, bits_id: str) -> None:
    lines = [f"bits_id: {bits_id}",
             f"run_started: {datetime.now().isoformat(timespec='seconds')}",
             f"git_commit: {run(['git', 'rev-parse', 'HEAD'])}",
             f"python: {sys.version.split()[0]}",
             f"platform: {platform.platform()}"]
    try:
        import torch
        cuda = torch.cuda.is_available()
        gpu = torch.cuda.get_device_name(0) if cuda else "none"
        lines.append(f"cuda_available: {cuda} (gpu: {gpu})")
    except Exception as exc:
        lines.append(f"torch: not importable ({exc})")
    for pkg in PACKAGES:
        try:
            lines.append(f"pkg {pkg}: {metadata.version(pkg)}")
        except metadata.PackageNotFoundError:
            lines.append(f"pkg {pkg}: NOT INSTALLED")
    for key in ("llm_backend", "llm_model", "embed_model", "chroma_dir", "top_k",
                "sim_threshold", "max_iterations", "tool_timeout_s", "context_budget_chars"):
        lines.append(f"setting {key}: {getattr(settings, key)}")
    (out / "environment.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def ingest(out: Path) -> None:
    from app.ingestion import ingest_files
    sample = ROOT / "data" / "sample"
    files = sorted(p for p in sample.iterdir() if p.is_file())
    report = {"chroma_dir": settings.chroma_dir, "files": [], "skipped_unsupported": [],
              "by_type": {}, "chunks_added": 0}
    for p in files:
        if p.suffix.lower() not in SUPPORTED:
            report["skipped_unsupported"].append(p.name)
            continue
        log(f"Ingesting {p.name} ({p.stat().st_size // 1024} KB)")
        t0 = time.time()
        rep = ingest_files([str(p)])
        secs = round(time.time() - t0, 1)
        report["files"].append({"file": p.name, "size_kb": p.stat().st_size // 1024,
                                "ok": p.name in rep.files_ok,
                                "error": rep.files_failed.get(p.name),
                                "chunks": rep.chunks_added, "by_type": rep.by_type,
                                "seconds": secs})
        report["chunks_added"] += rep.chunks_added
        for k, v in rep.by_type.items():
            report["by_type"][k] = report["by_type"].get(k, 0) + v
    (out / "ingest_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    log(f"Ingest done: {report['chunks_added']} chunks, by type {report['by_type']}")


def save_trace(path_base: Path, record: dict) -> None:
    path_base.with_suffix(".json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    with path_base.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test_id", "idx", "type", "tool", "latency_ms", "chunk_sources", "content"])
        for s in record["steps"]:
            sources = "; ".join(f"{c['source']}:{c.get('page')}" for c in s.get("chunks", []))
            w.writerow([record["test_id"], s["idx"], s["type"], s.get("tool") or "",
                        round(s.get("latency_ms", 0.0), 1), sources, s["content"][:500]])


def run_test(runner, test, traces: Path, bits_id: str, force: bool) -> dict:
    tid, purpose, question, fts, max_it, expected = test
    base = traces / tid
    if base.with_suffix(".json").exists() and not force:
        log(f"{tid}: output exists, skipping (use --force to re-run)")
        return json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    log(f"{tid}: {purpose} -> {question}")
    try:
        import torch
        torch.manual_seed(0)  # same sampling on the same hardware
    except Exception:
        pass
    req = AgentRequest(question=question,
                       file_types=[FileType(f) for f in fts] if fts else None,
                       max_iterations=max_it)
    t0 = time.time()
    steps = [s.model_dump(mode="json") for s in runner.stream(req, trace_id=f"{bits_id}-{tid}")]
    record = {"test_id": tid, "purpose": purpose, "question": question, "file_types": fts,
              "max_iterations": max_it, "expected_tool": expected,
              "wall_seconds": round(time.time() - t0, 1), "steps": steps}
    save_trace(base, record)
    log(f"{tid}: done in {record['wall_seconds']} s, tools {tools_used(record)}")
    return record


def tools_used(record: dict) -> list[str]:
    return [s["tool"] for s in record["steps"] if s["type"] == "action" and s.get("tool")]


def summarise(out: Path, records: list[dict], bits_id: str) -> None:
    usage, latency = Counter(), defaultdict(float)
    rows = []
    for r in records:
        for s in r["steps"]:
            if s["type"] == "action" and s.get("tool"):
                usage[s["tool"]] += 1
            latency[s["type"]] += s.get("latency_ms", 0.0)
        final = next((s["content"] for s in reversed(r["steps"]) if s["type"] == "final"), "")
        used = tools_used(r)
        rows.append({
            "test_id": r["test_id"], "purpose": r["purpose"], "question": r["question"],
            "tools_used": " > ".join(used) or "-",
            "expected_tool": r["expected_tool"] or "-",
            "expected_tool_used": "-" if not r["expected_tool"] else
                                  ("yes" if r["expected_tool"] in used else "no"),
            "heuristic_fallback": "yes" if any(s["type"] == "thought" and
                                               s["content"].startswith("Heuristic")
                                               for s in r["steps"]) else "no",
            "iteration_limit_hit": "yes" if any("max_iterations reached" in s["content"]
                                                for s in r["steps"]) else "no",
            "citations": " ".join(sorted(set(re.findall(r"\[[^\[\]]+:[^\[\]]+\]", final)))) or "-",
            "wall_seconds": r["wall_seconds"],
            "answer_start": " ".join(final.split())[:200],
        })
    stats = {"bits_id": bits_id, "tests": len(records), "tool_usage": dict(usage),
             "latency_ms_by_step_type": {k: round(v, 1) for k, v in latency.items()},
             "wall_seconds_by_test": {r["test_id"]: r["wall_seconds"] for r in records}}
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    with (out / "stats.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "key", "value"])
        for k, v in stats["tool_usage"].items():
            w.writerow(["tool_usage", k, v])
        for k, v in stats["latency_ms_by_step_type"].items():
            w.writerow(["latency_ms_by_step_type", k, v])
        for k, v in stats["wall_seconds_by_test"].items():
            w.writerow(["wall_seconds_by_test", k, v])
    if rows:
        with (out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    md = [f"# Lab test results - {bits_id}", "",
          "| Test | Purpose | Tools used | Expected tool used | Heuristic fallback | "
          "Limit hit | Citations | Seconds |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append(f"| {r['test_id']} | {r['purpose']} | {r['tools_used']} | "
                  f"{r['expected_tool_used']} | {r['heuristic_fallback']} | "
                  f"{r['iteration_limit_hit']} | {r['citations']} | {r['wall_seconds']} |")
    md += ["", "Full answers and every step: traces/<test>.json and .csv"]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--id", required=True, help="your BITS ID, e.g. 2025aa05019")
    ap.add_argument("--skip-ingest", action="store_true")
    ap.add_argument("--only", action="append", help="run only this test id (repeatable)")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if not re.fullmatch(r"20\d\d[a-z]{2}\d{5}", args.id):
        sys.exit(f"--id '{args.id}' does not look like a BITS ID (e.g. 2025aa05019)")
    if Path(settings.chroma_dir).resolve().is_relative_to(ROOT):
        log(f"WARNING: CHROMA_DIR ({settings.chroma_dir}) is inside the repo; "
            "set it to ~/workspace/run/chroma so the database is not committed.")

    out = ROOT / "results" / args.id
    traces = out / "traces"
    traces.mkdir(parents=True, exist_ok=True)

    log("Writing environment.txt")
    write_environment(out, args.id)
    log("Running unit tests")
    (out / "pytest.txt").write_text(
        run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]) + "\n",
        encoding="utf-8")
    if not args.skip_ingest:
        ingest(out)

    from app.agent import AgentRunner
    log("Loading the LLM (first run downloads it)")
    runner = AgentRunner()
    selected = [t for t in TESTS if not args.only or t[0] in args.only]
    records = []
    for test in selected:
        records.append(run_test(runner, test, traces, args.id, args.force))
        summarise(out, records, args.id)  # keep the summary current after each test
    log(f"All done. Outputs are in {out.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
