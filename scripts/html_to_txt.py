"""Convert a saved SEC filing (HTML / inline XBRL) into a plain .txt file.

Used to build the dataset's plain-text file from Alphabet's Q2 2026 Form 10-Q:
    python scripts/html_to_txt.py data/sample/goog-20260630.html data/sample/GOOG-10-Q-Q2-2026.txt

Standard library only. Block elements become line breaks, table cells are joined
with " | ", and the hidden XBRL header is dropped.
"""
import html
import re
import sys
from pathlib import Path


def html_to_text(raw: str) -> str:
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    s = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", s)          # hidden XBRL facts
    s = re.sub(r"(?is)<div[^>]*display:\s*none[^>]*>.*?</div>", " ", s)
    s = re.sub(r"(?i)</t[dh]\s*>", " | ", s)                        # table cells
    s = re.sub(r"(?i)<br\s*/?>|</(tr|li)\s*>", "\n", s)             # line breaks
    s = re.sub(r"(?i)</(p|div|h[1-6]|table)\s*>", "\n\n", s)         # paragraph breaks
    s = re.sub(r"<[^>]+>", " ", s)                                  # all other tags
    s = html.unescape(s).replace("\xa0", " ")
    lines = []
    for line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        line = re.sub(r"(\s*\|\s*)+", " | ", line).strip(" |")       # collapse empty cells
        lines.append(line)                                          # keep blanks: paragraphs
    text = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text) + "\n"


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/html_to_txt.py <input.html> <output.txt>")
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    text = html_to_text(src.read_text(encoding="utf-8", errors="ignore"))
    dst.write_text(text, encoding="utf-8")
    print(f"Wrote {dst} ({len(text):,} characters, {text.count(chr(10)):,} lines)")


if __name__ == "__main__":
    main()
