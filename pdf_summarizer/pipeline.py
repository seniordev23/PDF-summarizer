from __future__ import annotations

import logging
from pathlib import Path

from pdf_summarizer.analyze import analyze_document, check_ollama
from pdf_summarizer.config import AppConfig, load_config
from pdf_summarizer.extract import extract_text
from pdf_summarizer.ingest import page_count, read_metadata
from pdf_summarizer.models import PDFSummary
from pdf_summarizer.preprocess import (
    build_analysis_text,
    extract_abstract_section,
    guess_doc_type,
    normalize_whitespace,
)

logger = logging.getLogger(__name__)


def summarize_pdf(
    pdf_path: str | Path,
    *,
    config: AppConfig | None = None,
    force_ocr: bool = False,
    model: str | None = None,
    skip_ollama_check: bool = False,
    max_summary_sentences: int | None = None,
) -> PDFSummary:
    cfg = config or load_config()
    if model:
        cfg = cfg.model_copy(deep=True)
        cfg.ollama.model = model
    if max_summary_sentences is not None:
        cfg = cfg.model_copy(deep=True)
        cfg.extraction.max_summary_sentences = max(1, int(max_summary_sentences))

    if not skip_ollama_check:
        error = check_ollama(cfg.ollama)
        if error:
            raise RuntimeError(error)

    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    metadata = read_metadata(path)
    pages = page_count(path)
    raw_text, used_ocr = extract_text(
        path,
        min_chars_per_page=cfg.extraction.min_chars_per_page,
        max_pages=cfg.extraction.max_pages_for_analysis,
        force_ocr=force_ocr,
        ocr_dpi=cfg.extraction.ocr_dpi,
        tesseract_cmd=cfg.extraction.tesseract_cmd,
    )

    if not raw_text.strip():
        raise ValueError("No text could be extracted from this PDF.")

    text = normalize_whitespace(raw_text)
    existing_abstract = extract_abstract_section(text)
    heuristic = guess_doc_type(text, pages)
    analysis_text = build_analysis_text(
        text,
        max_chars=cfg.extraction.max_chars_for_llm,
        metadata=metadata,
        heuristic_doc_type=heuristic,
        existing_abstract=existing_abstract,
    )

    return analyze_document(
        analysis_text,
        config=cfg.ollama,
        page_count=pages,
        used_ocr=used_ocr,
        metadata=metadata,
        heuristic_doc_type=heuristic,
        existing_abstract=existing_abstract,
        max_summary_sentences=cfg.extraction.max_summary_sentences,
    )
