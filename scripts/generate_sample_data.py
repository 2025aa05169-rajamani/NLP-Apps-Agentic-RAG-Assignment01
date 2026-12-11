"""Generate sample finance files covering all 4 types. Owner: Dev A.
Run: python scripts/generate_sample_data.py
"""
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path("data/sample")
OUT.mkdir(parents=True, exist_ok=True)

LOREM = ("Revenue grew {g}% year over year. Operating margin was {m}%. Management expects "
         "capital expenditure of ${c} million next fiscal year. Tax rules: long-term capital gains "
         "held over one year are taxed at preferential rates. ")


def make_pdf(name: str, pages: int, title: str):
    c = canvas.Canvas(str(OUT / name), pagesize=A4)
    for p in range(1, pages + 1):
        c.setFont("Helvetica-Bold", 14)
        c.drawString(50, 800, f"{title} - Section {p}")
        c.setFont("Helvetica", 10)
        y = 770
        for i in range(12):
            c.drawString(50, y, (LOREM.format(g=5 + p, m=20 + i, c=100 + p * 10))[:110])
            y -= 18
        c.showPage()
    c.save()


make_pdf("annual_report_long.pdf", 20, "ACME Corp Annual Report FY2025")  # long
make_pdf("quick_reference_short.pdf", 2, "Tax Quick Reference")            # short

(OUT / "earnings_call_faq.txt").write_text(
    "Q: What was ACME's Q3 revenue?\nA: Revenue was $120 million, up from $100 million.\n\n"
    "Q: What is the dividend policy?\nA: ACME pays a quarterly dividend of $0.25 per share.\n\n"
    "Q: What is the guidance for FY2026?\nA: Revenue growth of 8-10% with stable margins.\n",
    encoding="utf-8")

img = Image.new("RGB", (600, 220), "white")
d = ImageDraw.Draw(img)
rows = ["Metric        Q2     Q3", "Revenue ($M)  100    120", "Net Income    15     21", "EPS ($)       1.50   2.10"]
for i, r in enumerate(rows):
    d.text((20, 20 + i * 40), r, fill="black")
img.save(OUT / "financial_table.png")
print(f"Sample data written to {OUT.resolve()}")
