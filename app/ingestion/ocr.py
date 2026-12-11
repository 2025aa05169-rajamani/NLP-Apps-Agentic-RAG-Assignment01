"""Image -> text via Tesseract OCR and BLIP caption. Owner: Dev A."""
import cv2
import numpy as np

from app.config import settings


def ocr_text(path: str) -> str:
    try:
        import pytesseract
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        return pytesseract.image_to_string(img)
    except Exception:  # Tesseract missing -> rely on caption
        return ""


_blip = None


def caption(path: str) -> str:
    """TODO(Dev A): load Salesforce/blip-image-captioning-base lazily, return caption."""
    global _blip
    try:
        from PIL import Image
        from transformers import pipeline
        if _blip is None:
            _blip = pipeline("image-to-text", model="Salesforce/blip-image-captioning-base")
        return _blip(Image.open(path).convert("RGB"))[0]["generated_text"]
    except Exception:
        return ""
