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
    ("How much revenue did ACME report in its third quarter?", "earnings_call_faq.txt", "120"),
    ("What is the dividend policy?", "earnings_call_faq.txt", "dividend"),
    ("How often does ACME pay dividends?", "earnings_call_faq.txt", "quarterly"),
    ("What is the quarterly dividend per share?", "earnings_call_faq.txt", "0.25"),
    ("FY2026 guidance revenue growth", "earnings_call_faq.txt", "8-10"),
    ("What revenue growth range did management guide for FY2026?", "earnings_call_faq.txt", "8-10"),
    ("What were the expected margins in the FY2026 guidance?", "earnings_call_faq.txt", "stable margins"),
    ("long-term capital gains tax rate", "quick_reference_short.pdf", "capital gains"),
    ("How long must an investment be held for long-term tax treatment?", "quick_reference_short.pdf", "over one year"),
    ("What tax treatment applies to long-term capital gains?", "quick_reference_short.pdf", "preferential rates"),
    ("Find the Tax Quick Reference document.", "quick_reference_short.pdf", "Tax Quick Reference"),
    ("capital expenditure next fiscal year", "annual_report_long.pdf", "capital expenditure"),
    ("What capital expenditure is planned for the next fiscal year?", "annual_report_long.pdf", "capital expenditure"),
    ("What was the annual report's revenue growth year over year?", "annual_report_long.pdf", "Revenue grew"),
    ("What operating margin information is in the annual report?", "annual_report_long.pdf", "Operating margin"),
    ("EPS and net income table", "financial_table.png", None),
    ("What was Q3 net income in the financial table?", "financial_table.png", "21"),
    ("Compare Q2 and Q3 revenue in the image table.", "financial_table.png", "100"),
    ("What EPS values are shown in the screenshot?", "financial_table.png", "2.10"),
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
