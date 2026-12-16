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
    chunks: list[str] = []
    cur = ""

    def bounded_units(paragraph: str) -> list[str]:
        units: list[str] = []
        hard_size = size - overlap if overlap else size
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            while len(sentence) > hard_size:
                cut = sentence.rfind(" ", 0, hard_size + 1)
                if cut < hard_size // 2:
                    cut = hard_size
                units.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if sentence:
                units.append(sentence)
        return units

    for p in paras:
        for unit in bounded_units(p):
            candidate = f"{cur}\n{unit}".strip() if cur else unit
            if len(candidate) <= size:
                cur = candidate
                continue
            if cur:
                chunks.append(cur)
            carry_limit = min(overlap, max(0, size - len(unit) - 1))
            carry = cur[-carry_limit:].lstrip() if carry_limit else ""
            cur = f"{carry}\n{unit}".strip() if carry else unit
    if cur:
        chunks.append(cur)
    return chunks
