"""Image -> text via RapidOCR (pip-only, no system binary), plus BLIP caption. Owner: Dev A."""
import logging

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_rapid = None


def _rapid_blocks(path: str) -> list[str]:
    """RapidOCR (ONNX runtime, no system binary). Lines are grouped into blocks by vertical gap."""
    global _rapid
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        logger.warning("rapidocr-onnxruntime is not installed; run: pip install rapidocr-onnxruntime")
        return []
    try:
        with Image.open(path) as im:
            img = np.asarray(im.convert("RGB"))[:, :, ::-1].copy()  # RGB -> BGR
    except Exception as exc:
        raise ValueError(f"Could not decode image: {path}") from exc
    if _rapid is None:
        _rapid = RapidOCR()
    try:
        result, _ = _rapid(img)
    except Exception as exc:
        logger.warning("RapidOCR failed: %s", exc)
        return []
    if not result:
        return []
    # each item: [box(4 points), text, score]; sort top-to-bottom, then left-to-right
    lines = sorted(((min(p[1] for p in b), max(p[1] for p in b), min(p[0] for p in b), t.strip())
                    for b, t, _ in result if t.strip()))
    if not lines:
        return []
    heights = sorted(bot - top for top, bot, _, _ in lines)
    gap_limit = 1.0 * heights[len(heights) // 2]
    blocks, cur, prev_bot = [], [], None
    for top, bot, _, text in lines:
        if prev_bot is not None and top - prev_bot > gap_limit:
            blocks.append(" ".join(cur))
            cur = []
        cur.append(text)
        prev_bot = bot
    if cur:
        blocks.append(" ".join(cur))
    return blocks


def ocr_blocks(path: str) -> list[str]:
    return _rapid_blocks(path)


def ocr_text(path: str) -> str:
    """Compatibility helper that joins the per-block OCR text."""
    return "\n\n".join(ocr_blocks(path))


_blip = None


def caption(path: str) -> str:
    """Generate an optional BLIP caption; initialize the model only on first use."""
    global _blip
    from PIL import Image
    from transformers import pipeline

    if _blip is None:
        _blip = pipeline("image-to-text", model="Salesforce/blip-image-captioning-base")
    with Image.open(path) as image:
        result = _blip(image.convert("RGB"))
    if not result or not result[0].get("generated_text"):
        return ""
    return str(result[0]["generated_text"]).strip()
