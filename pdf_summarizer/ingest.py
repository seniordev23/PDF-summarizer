from __future__ import annotations

from pathlib import Path

import fitz


def read_metadata(pdf_path: str | Path) -> dict[str, str | None]:
    doc = fitz.open(pdf_path)
    try:
        meta = doc.metadata or {}
        return {
            "title": _clean(meta.get("title")),
            "author": _clean(meta.get("author")),
            "subject": _clean(meta.get("subject")),
            "creator": _clean(meta.get("creator")),
            "producer": _clean(meta.get("producer")),
            "creation_date": _clean(meta.get("creationDate")),
            "modification_date": _clean(meta.get("modDate")),
        }
    finally:
        doc.close()


def page_count(pdf_path: str | Path) -> int:
    doc = fitz.open(pdf_path)
    try:
        return doc.page_count
    finally:
        doc.close()


def _clean(value: str | None) -> str | None:
    if not value:
        return None
    stripped = value.strip()
    return stripped or None
