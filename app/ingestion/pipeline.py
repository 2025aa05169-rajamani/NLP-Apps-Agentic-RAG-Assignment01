"""Multi-format ingestion. Owner: Dev A."""
import hashlib
from pathlib import Path

from app.ingestion.chunking import split_text
from app.ingestion.ocr import caption, ocr_text
from app.schemas import Chunk, FileType, IngestReport

LONG_PDF_PAGES = 15  # >= this many pages => long PDF
IMG_EXT = {".png", ".jpg", ".jpeg"}


def _cid(source: str, i: int, text: str) -> str:
    return hashlib.md5(f"{source}:{i}:{text[:50]}".encode()).hexdigest()


def _pdf_pages(path: Path) -> list[str]:
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        return [(p.extract_text() or "") for p in pdf.pages]


def load_file(path: Path) -> list[Chunk]:
    ext, name = path.suffix.lower(), path.name
    chunks: list[Chunk] = []
    if ext == ".pdf":
        pages = _pdf_pages(path)
        ft = FileType.PDF_LONG if len(pages) >= LONG_PDF_PAGES else FileType.PDF_SHORT
        for pno, txt in enumerate(pages, 1):
            for i, c in enumerate(split_text(txt, ft.value)):
                chunks.append(Chunk(chunk_id=_cid(name, pno * 1000 + i, c), text=c,
                                    source=name, file_type=ft, page=pno))
    elif ext == ".txt":
        txt = path.read_text(encoding="utf-8", errors="ignore")
        for i, c in enumerate(split_text(txt, "txt")):
            chunks.append(Chunk(chunk_id=_cid(name, i, c), text=c, source=name, file_type=FileType.TXT))
    elif ext in IMG_EXT:
        parts = [("ocr", ocr_text(str(path))), ("caption", caption(str(path)))]
        for kind, txt in parts:
            for i, c in enumerate(split_text(txt, "image") if txt.strip() else []):
                chunks.append(Chunk(chunk_id=_cid(name + kind, i, c), text=c, source=name,
                                    file_type=FileType.IMAGE, extra={"kind": kind}))
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    return chunks


def ingest_files(paths: list[str]) -> IngestReport:
    from app.vectorstore import get_store
    store, rep = get_store(), IngestReport()
    for p in paths:
        try:
            chunks = load_file(Path(p))
            n = store.add_chunks(chunks)
            rep.files_ok.append(Path(p).name)
            rep.chunks_added += n
            for c in chunks:
                rep.by_type[c.file_type.value] = rep.by_type.get(c.file_type.value, 0) + 1
        except Exception as e:
            rep.files_failed[Path(p).name] = str(e)
    return rep
