from __future__ import annotations

import re

ABSTRACT_PATTERNS = (
    re.compile(
        r"(?is)\babstract\b[:\s]*(.{80,4000}?)"
        r"(?=\n\s*(introduction|keywords|key\s*words|1[\.\s]+introduction|index|contents)\b)",
    ),
    re.compile(
        r"(?is)\babstract\b[:\s–-]*\s*(.{80,4000}?)"
        r"(?=\n\s*(?:1[\.\s]+)?introduction\b)",
    ),
    re.compile(
        r"(?is)^\s*abstract\s*$[\s\n]+(.{80,4000}?)(?=\n\s*\n)",
    ),
)
ISBN_PATTERN = re.compile(r"\b97[89][-\s]?\d{1,5}[-\s]?\d{1,7}[-\s]?\d{1,7}[-\s]?\d[\dXx]\b")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_abstract_section(text: str) -> str | None:
    head = text[:20000]
    for pattern in ABSTRACT_PATTERNS:
        match = pattern.search(head)
        if not match:
            continue
        abstract = normalize_whitespace(match.group(1))
        if len(abstract) >= 80:
            return abstract
    return None


def count_sentences(text: str) -> int:
    text = text.strip()
    if not text:
        return 0
    return len([part for part in SENTENCE_SPLIT.split(text) if part.strip()])


def limit_sentences(text: str, max_sentences: int = 5) -> str:
    text = text.strip()
    if not text or max_sentences < 1:
        return text

    parts = [part.strip() for part in SENTENCE_SPLIT.split(text) if part.strip()]
    if len(parts) <= max_sentences:
        return text
    return " ".join(parts[:max_sentences])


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
        f"Abstract found in PDF: {'yes' if existing_abstract else 'no'}",
    ]
    if existing_abstract:
        parts.append(
            "Detected abstract (use this as the primary source for abstract_or_summary):\n"
            f"{existing_abstract[:3500]}"
        )

    budget = max_chars - sum(len(part) for part in parts) - 50
    excerpt = text[: max(budget, 2000)]
    parts.append(f"Document excerpt:\n{excerpt}")
    return "\n\n".join(parts)
