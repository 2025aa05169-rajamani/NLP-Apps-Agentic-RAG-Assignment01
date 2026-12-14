"""Retrieval evaluation (hit@k). Owner: Dev A.
Run after: python scripts/generate_sample_data.py
Usage: python scripts/eval_retrieval.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingestion.pipeline import ingest_files  # noqa: E402
from app.vectorstore import get_store  # noqa: E402

# (query, expected source file, optional substring expected in the hit text)
EVAL_SET = [
    ("What was ACME's Q3 revenue?", "earnings_call_faq.txt", "120"),
    ("What is the dividend policy?", "earnings_call_faq.txt", "dividend"),
    ("FY2026 guidance revenue growth", "earnings_call_faq.txt", "8-10"),
    ("long-term capital gains tax rate", "quick_reference_short.pdf", "capital gains"),
    ("capital expenditure next fiscal year", "annual_report_long.pdf", "capital expenditure"),
    ("EPS and net income table", "financial_table.png", None),
]


def main(ks=(1, 3, 5)):
    sample = Path("data/sample")
    files = [str(p) for p in sample.iterdir() if p.is_file()]
    print(ingest_files(files).model_dump())
    store = get_store()
    for k in ks:
        hits = 0
        for q, src, sub in EVAL_SET:
            res = store.search(q, k=k, threshold=0.0)
            ok = any(r.source == src and (sub is None or sub.lower() in r.text.lower()) for r in res)
            hits += ok
        print(f"hit@{k}: {hits}/{len(EVAL_SET)} = {hits / len(EVAL_SET):.2f}")


if __name__ == "__main__":
    main()
