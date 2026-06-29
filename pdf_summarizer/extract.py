from __future__ import annotations

import io
import logging
from pathlib import Path

import fitz

from pdf_summarizer.ocr_setup import (
    INSTALL_HINT,
    TesseractNotInstalledError,
    ensure_tesseract,
    is_tesseract_available,
)

logger = logging.getLogger(__name__)


def _extract_page_text(page: fitz.Page) -> str:
    """Try multiple PyMuPDF modes; some publisher PDFs need dict/blocks extraction."""
    text = page.get_text("text").strip()
    if len(text) >= 40:
        return text

    block_text = page.get_text("blocks")
    if isinstance(block_text, list):
        parts = [block[4] for block in block_text if len(block) > 4 and isinstance(block[4], str)]
        joined = "\n".join(parts).strip()
        if len(joined) > len(text):
            text = joined

    if len(text) >= 40:
        return text

    page_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_LIGATURES)
    span_parts: list[str] = []
    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                span_parts.append(span.get("text", ""))
    span_text = " ".join(span_parts).strip()
    if len(span_text) > len(text):
        text = span_text

    return text


def _ocr_page(page: fitz.Page, dpi: int, tesseract_cmd: str | None) -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "OCR requires pytesseract and Pillow. Install Tesseract OCR separately."
        ) from exc

    ensure_tesseract(tesseract_cmd)

    matrix = fitz.Matrix(dpi / 72, dpi / 72)
    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    return pytesseract.image_to_string(image).strip()


def extract_text(
    pdf_path: str | Path,
    *,
    min_chars_per_page: int = 40,
    max_pages: int | None = None,
    force_ocr: bool = False,
    ocr_dpi: int = 150,
    tesseract_cmd: str | None = None,
) -> tuple[str, bool]:
    """Return (full_text, used_ocr)."""
    if force_ocr and not is_tesseract_available(tesseract_cmd):
        raise TesseractNotInstalledError(INSTALL_HINT)

    doc = fitz.open(pdf_path)
    used_ocr = False
    chunks: list[str] = []
    ocr_needed = False
    ocr_failed = False
    tesseract_error: str | None = None

    try:
        limit = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        for index in range(limit):
            page = doc[index]
            text = "" if force_ocr else _extract_page_text(page)

            if force_ocr or len(text) < min_chars_per_page:
                ocr_needed = True
                try:
                    ocr_text = _ocr_page(page, ocr_dpi, tesseract_cmd)
                    if len(ocr_text) > len(text):
                        text = ocr_text
                        used_ocr = True
                except TesseractNotInstalledError:
                    raise
                except Exception as exc:
                    ocr_failed = True
                    tesseract_error = str(exc)
                    logger.warning("OCR failed on page %s: %s", index + 1, exc)

            if text:
                chunks.append(text)
    finally:
        doc.close()

    if not chunks:
        if ocr_needed and not is_tesseract_available(tesseract_cmd):
            raise TesseractNotInstalledError(
                "This PDF has little or no extractable text (likely scanned). "
                + INSTALL_HINT
            )
        if ocr_needed and ocr_failed:
            raise RuntimeError(
                "No text could be extracted. OCR was attempted but failed. "
                f"Details: {tesseract_error or 'unknown error'}"
            )
        raise ValueError("No text could be extracted from this PDF.")

    return "\n\n".join(chunks), used_ocr
