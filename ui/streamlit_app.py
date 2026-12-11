"""Streamlit UI. Owner: Dev C."""
import json
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

API = "http://localhost:8000"
st.set_page_config(page_title="Finance Agentic RAG", layout="wide")
st.title("Finance & Market Analysis – Agentic RAG")

with st.sidebar:
    st.header("Documents")
    files = st.file_uploader("Upload PDF / TXT / PNG / JPG", accept_multiple_files=True,
                             type=["pdf", "txt", "png", "jpg", "jpeg"])
    if st.button("Ingest") and files:
        r = requests.post(f"{API}/ingest", files=[("files", (f.name, f.getvalue())) for f in files])
        st.json(r.json()) if r.ok else st.error(r.text)
    st.header("Settings")
    show_trace = st.toggle("Show agent trace", True)
    types = st.multiselect("File types", ["pdf_long", "pdf_short", "txt", "image"])
    max_it = st.slider("Max iterations", 1, 10, 6)
    st.header("Task B (Multi-Agent)")
    show_design = st.checkbox("Show Task B design", False)
    mode = "multi" if st.checkbox("Use multi-agent mode (placeholder)", False) else "single"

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
        import sseclient
        resp = requests.post(f"{API}/chat", json=payload, stream=True)
        for ev in sseclient.SSEClient(resp).events():
            data = json.loads(ev.data)
            if ev.event == "answer":
                ans_box.markdown(data["content"])
            elif ev.event == "done":
                trace_id = data["trace_id"]
            elif ev.event == "step" and show_trace:
                with right.expander(f"{data['idx']}. {data['type']} {data.get('tool') or ''} "
                                    f"({data['latency_ms']:.0f} ms)"):
                    st.write(data["content"])
                    for c in data.get("chunks", []):
                        st.caption(f"{c['source']} p.{c['page']} score={c['score']:.2f}")
                        st.text(c["text"][:300])
        st.session_state["last_trace"] = trace_id

with tab_stats:
    tid = st.session_state.get("last_trace")
    if tid:
        for fmt in ("json", "csv"):
            st.download_button(f"Export trace ({fmt})", requests.get(
                f"{API}/traces/{tid}/export", params={"fmt": fmt}).text, f"{tid}.{fmt}")
    s = requests.get(f"{API}/stats").json() if st.button("Refresh stats") else None
    if s:
        st.json(s)
        st.bar_chart(pd.Series(s.get("latency_ms_by_step", {})))
