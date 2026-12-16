"""Image -> text via Tesseract OCR and BLIP caption. Owner: Dev A."""
import logging

import cv2
import numpy as np

from app.config import settings

logger = logging.getLogger(__name__)


def ocr_blocks(path: str) -> list[str]:
    try:
        import pytesseract
    except ImportError:
        logger.warning("pytesseract is not installed; image OCR is unavailable.")
        return []
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Could not decode image: {path}")
    img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    try:
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract OCR failed; image captioning may be used instead: %s", exc)
        return []
    grouped: dict[int, list[str]] = {}
    for block, word in zip(data["block_num"], data["text"]):
        word = word.strip()
        if word:
            grouped.setdefault(int(block), []).append(word)
    return [" ".join(words) for words in grouped.values()]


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
