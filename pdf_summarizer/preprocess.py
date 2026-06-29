from __future__ import annotations

import re

ABSTRACT_PATTERN = re.compile(
    r"(?is)\babstract\b[:\s]*(.{80,4000}?)(?=\n\s*(introduction|keywords|1[\.\s]+introduction|index|contents)\b)",
)
ISBN_PATTERN = re.compile(r"\b97[89][-\s]?\d{1,5}[-\s]?\d{1,7}[-\s]?\d{1,7}[-\s]?\d[\dXx]\b")


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_abstract_section(text: str) -> str | None:
    match = ABSTRACT_PATTERN.search(text)
    if not match:
        return None
    return normalize_whitespace(match.group(1))


def guess_doc_type(text: str, page_count: int) -> str:
    lowered = text.lower()
    if page_count >= 120 or "isbn" in lowered or ISBN_PATTERN.search(text):
        return "book"
    if re.search(r"\bchapter\s+\d+\b", lowered):
        return "book"
    if page_count <= 30 and lowered.count("\n- ") > 20:
        return "slides"
    if "abstract" in lowered and "references" in lowered:
        return "paper"
    if "journal" in lowered or "doi:" in lowered or "doi.org" in lowered:
        return "journal_article"
    if "thesis" in lowered or "dissertation" in lowered:
        return "thesis"
    if "annual report" in lowered or "white paper" in lowered:
        return "report"
    return "other"


def limit_sentences(text: str, max_sentences: int = 5) -> str:
    text = text.strip()
    if not text or max_sentences < 1:
        return text

    parts = re.split(r"(?<=[.!?])\s+", text)
    parts = [part.strip() for part in parts if part.strip()]
    if len(parts) <= max_sentences:
        return text
    return " ".join(parts[:max_sentences])


def build_analysis_text(
    text: str,
    *,
    max_chars: int,
    metadata: dict,
    heuristic_doc_type: str,
    existing_abstract: str | None,
) -> str:
    parts = [
        f"Heuristic document type: {heuristic_doc_type}",
        f"Metadata hints: {metadata}",
    ]
    if existing_abstract:
        parts.append(f"Detected abstract section:\n{existing_abstract[:2500]}")

    budget = max_chars - sum(len(part) for part in parts) - 50
    excerpt = text[: max(budget, 2000)]
    parts.append(f"Document excerpt:\n{excerpt}")
    return "\n\n".join(parts)
