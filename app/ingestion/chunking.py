"""Chunking strategies. Owner: Dev A. See design.md section 5."""
import re

# (size_chars, overlap_chars) ~ 4 chars/token
PROFILES = {
    "pdf_long": (3200, 480),   # 800 tok / 120 overlap
    "pdf_short": (1600, 240),  # 400 / 60
    "txt": (1600, 240),
    "image": (1600, 0),
}


def split_text(text: str, file_type: str) -> list[str]:
    size, overlap = PROFILES[file_type]
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if len(cur) + len(p) + 1 <= size:
            cur = f"{cur}\n{p}".strip()
            continue
        if cur:
            chunks.append(cur)
            cur = cur[-overlap:] if overlap else ""
        while len(p) > size:  # oversize paragraph: hard split
            chunks.append(p[:size])
            p = p[size - overlap:]
        cur = f"{cur}\n{p}".strip()
    if cur:
        chunks.append(cur)
    return chunks
