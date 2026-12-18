"""Streamlit UI. Owner: Dev C."""
import json
import sys
from pathlib import Path

# Streamlit only adds ui/ to sys.path; add the project root so `app` is importable.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import requests  # noqa: E402
import streamlit as st  # noqa: E402

from app.config import settings  # noqa: E402

API = settings.api_url.rstrip("/")


class _Event:
    def __init__(self, event: str, data: str):
        self.event, self.data = event, data


def _sse_events(resp):
    """Minimal SSE parser (avoids the sseclient package, whose variants differ)."""
    event, data = "message", []
    for raw in resp.iter_lines(decode_unicode=True):
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        line = (raw or "").rstrip("\r")
        if not line:  # blank line = end of event
            if data:
                yield _Event(event, "\n".join(data))
            event, data = "message", []
        elif line.startswith(":"):
            continue  # comment / keep-alive ping
        elif line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip(" "))
    if data:
        yield _Event(event, "\n".join(data))


st.set_page_config(page_title="Finance Agentic RAG", layout="wide")
st.title("Finance & Market Analysis – Agentic RAG")

with st.sidebar:
    st.header("Documents")
    files = st.file_uploader("Upload PDF / TXT / PNG / JPG", accept_multiple_files=True,
                             type=["pdf", "txt", "png", "jpg", "jpeg"])
    if st.button("Ingest") and files:
        try:
            r = requests.post(f"{API}/ingest", files=[("files", (f.name, f.getvalue())) for f in files],
                              timeout=300)
            st.json(r.json()) if r.ok else st.error(r.text)
        except requests.RequestException as exc:
            st.error(f"Could not reach the API: {exc}")
    st.header("Settings")
    show_trace = st.toggle("Show agent trace", True)
    types = st.multiselect("File types", ["pdf_long", "pdf_short", "txt", "image"])
    max_it = st.slider("Max iterations", 1, 6, 6)
    st.header("Task B (Multi-Agent)")
    show_design = st.checkbox("Show Task B design", False)
    use_multi = st.checkbox("Use multi-agent mode (placeholder)", False,
                            disabled=not settings.enable_multi_agent)
    if not settings.enable_multi_agent:
        st.caption("Enable ENABLE_MULTI_AGENT to try the placeholder mode.")
    mode = "multi" if use_multi else "single"

if show_design and Path("design.md").exists():
    txt = Path("design.md").read_text(encoding="utf-8")
    with st.expander("Task B design (design.md §10)", expanded=True):
        st.markdown(txt[txt.find("## 10."):txt.find("## 11.")])

tab_chat, tab_stats = st.tabs(["Ask", "Stats & Export"])

with tab_chat:
    q = st.text_input("Ask a finance question")
    if st.button("Run") and q:
        left, right = st.columns(2)
        left.subheader("Final Response")
        right.subheader("Agent Execution Trace")
        ans_box, trace_id = left.empty(), None
        payload = {"question": q, "file_types": types or None, "max_iterations": max_it, "mode": mode}
        try:
            resp = requests.post(f"{API}/chat", json=payload, stream=True, timeout=(10, 300))
            if not resp.ok:
                st.error(resp.text)
            else:
                for ev in _sse_events(resp):
                    data = json.loads(ev.data)
                    if ev.event == "answer":
                        ans_box.markdown(data["content"])
                    elif ev.event == "done":
                        trace_id = data["trace_id"]
                    elif ev.event == "error":
                        st.error(data["content"])
                    elif ev.event == "step" and show_trace:
                        with right.expander(f"{data['idx']}. {data['type']} {data.get('tool') or ''} "
                                            f"({data['latency_ms']:.0f} ms)"):
                            st.write(data["content"])
                            for c in data.get("chunks", []):
                                st.caption(f"{c['source']} p.{c['page']} score={c['score']:.2f}")
                                st.text(c["text"][:300])
        except requests.RequestException as exc:
            st.error(f"Could not complete the request: {exc}")
        st.session_state["last_trace"] = trace_id

with tab_stats:
    tid = st.session_state.get("last_trace")
    if tid:
        for fmt in ("json", "csv"):
            try:
                export_response = requests.get(f"{API}/traces/{tid}/export", params={"fmt": fmt}, timeout=30)
                if export_response.ok:
                    st.download_button(f"Export trace ({fmt})", export_response.text, f"{tid}.{fmt}")
                else:
                    st.error(export_response.text)
            except requests.RequestException as exc:
                st.error(f"Could not export trace: {exc}")
    try:
        if st.button("Refresh stats"):
            stats_response = requests.get(f"{API}/stats", timeout=30)
            stats_response.raise_for_status()
            s = stats_response.json()
        else:
            s = None
    except requests.RequestException as exc:
        st.error(f"Could not load stats: {exc}")
        s = None
    if s:
        st.json(s)
        st.bar_chart(pd.Series(s.get("latency_ms_by_step", {})))
        # Export tool-usage statistics and latency breakdown (brief: exportable trace reports)
        st.download_button("Export stats (json)", json.dumps(s, indent=2), "stats.json",
                           mime="application/json")
        rows = ["metric,key,value"]
        rows += [f"tool_usage,{k},{v}" for k, v in s.get("tool_usage", {}).items()]
        rows += [f"latency_ms_by_step,{k},{v:.1f}" for k, v in s.get("latency_ms_by_step", {}).items()]
        rows += [f"totals,{k},{v}" for k, v in s.items() if isinstance(v, (int, float))]
        st.download_button("Export stats (csv)", "\n".join(rows), "stats.csv", mime="text/csv")
