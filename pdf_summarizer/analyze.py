from __future__ import annotations

import json
import logging
from typing import Any, Literal

import ollama

from pdf_summarizer.config import OllamaConfig
from pdf_summarizer.models import DocType, PDFSummary
from pdf_summarizer.preprocess import count_sentences, limit_sentences

logger = logging.getLogger(__name__)


def _system_prompt(max_summary_sentences: int, has_abstract: bool) -> str:
    if has_abstract:
        summary_rule = (
            f"The PDF contains an Abstract section. Rewrite it as at most "
            f"{max_summary_sentences} complete sentences. Keep the original meaning."
        )
    else:
        summary_rule = (
            f"The PDF has no Abstract section. Write a summary of exactly "
            f"{max_summary_sentences} complete sentences from the document content."
        )

    return f"""You analyze documents from PDF text extracts.
Return ONLY valid JSON with these keys:
- title (string)
- abstract_or_summary (string)
- publication_date (string ISO YYYY-MM-DD or YYYY, or null if unknown)
- document_type (one of: paper, journal_article, book, report, thesis, slides, other)
- authors (array of strings)
- confidence (number 0 to 1)

Rules:
- {summary_rule}
- abstract_or_summary MUST be {max_summary_sentences} sentences or fewer.
- Prefer the real publication date over file creation date.
- Use metadata only as hints; extracted text is more reliable.
- If unsure, set confidence below 0.6."""


def _client(config: OllamaConfig) -> ollama.Client:
    return ollama.Client(host=config.host, timeout=config.timeout_seconds)


def check_ollama(config: OllamaConfig) -> str | None:
    """Return error message if Ollama is unreachable or model missing."""
    try:
        client = _client(config)
        models = client.list().get("models", [])
        names = {m.get("model", m.get("name", "")) for m in models}
        if config.model not in names and f"{config.model}:latest" not in names:
            available = ", ".join(sorted(n for n in names if n)) or "(none)"
            return (
                f"Model '{config.model}' not found. Pull it with: ollama pull {config.model}\n"
                f"Installed models: {available}"
            )
        return None
    except Exception as exc:
        return (
            f"Cannot reach Ollama at {config.host}. Install from https://ollama.com and run 'ollama serve'.\n"
            f"Details: {exc}"
        )


def _resolve_summary(
    existing_abstract: str | None,
    llm_summary: str,
    max_summary_sentences: int,
) -> tuple[str, Literal["abstract", "generated"]]:
    if existing_abstract and len(existing_abstract.strip()) >= 40:
        abstract = existing_abstract.strip()
        if count_sentences(abstract) <= max_summary_sentences:
            return limit_sentences(abstract, max_summary_sentences), "abstract"

        condensed = limit_sentences(llm_summary, max_summary_sentences)
        if condensed and condensed != "No summary could be generated.":
            return condensed, "abstract"

        return limit_sentences(abstract, max_summary_sentences), "abstract"

    return limit_sentences(llm_summary, max_summary_sentences), "generated"


def analyze_document(
    analysis_text: str,
    *,
    config: OllamaConfig,
    page_count: int,
    used_ocr: bool,
    metadata: dict,
    heuristic_doc_type: str,
    existing_abstract: str | None = None,
    max_summary_sentences: int = 5,
) -> PDFSummary:
    has_abstract = bool(existing_abstract and len(existing_abstract.strip()) >= 40)

    client = _client(config)
    response = client.chat(
        model=config.model,
        messages=[
            {
                "role": "system",
                "content": _system_prompt(max_summary_sentences, has_abstract),
            },
            {"role": "user", "content": analysis_text},
        ],
        format="json",
        options={"num_ctx": 4096, "temperature": 0.2},
    )

    raw = response["message"]["content"]
    data: dict[str, Any] = json.loads(raw)

    llm_summary = str(data.get("abstract_or_summary") or "No summary could be generated.")
    summary, summary_source = _resolve_summary(
        existing_abstract,
        llm_summary,
        max_summary_sentences,
    )

    doc_type = _coerce_doc_type(data.get("document_type"))
    authors = data.get("authors") or []
    if not isinstance(authors, list):
        authors = [str(authors)]

    return PDFSummary(
        title=str(data.get("title") or metadata.get("title") or "Untitled"),
        abstract_or_summary=summary,
        publication_date=_normalize_date(data.get("publication_date")),
        document_type=doc_type,
        authors=[str(a) for a in authors if a],
        confidence=float(data.get("confidence") or 0.5),
        page_count=page_count,
        used_ocr=used_ocr,
        source_metadata=metadata,
        heuristic_doc_type=heuristic_doc_type,
        summary_source=summary_source,
    )


def _coerce_doc_type(value: Any) -> DocType:
    allowed: set[str] = {
        "paper",
        "journal_article",
        "book",
        "report",
        "thesis",
        "slides",
        "other",
    }
    if isinstance(value, str) and value in allowed:
        return value  # type: ignore[return-value]
    return "other"


def _normalize_date(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
