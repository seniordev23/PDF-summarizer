from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

DocType = Literal[
    "paper",
    "journal_article",
    "book",
    "report",
    "thesis",
    "slides",
    "other",
]


class PDFSummary(BaseModel):
    title: str
    abstract_or_summary: str
    publication_date: Optional[str] = None
    document_type: DocType = "other"
    authors: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    page_count: int = 0
    used_ocr: bool = False
    source_metadata: dict = Field(default_factory=dict)
    heuristic_doc_type: str = "other"
    summary_source: Literal["abstract", "generated"] = "generated"

    def to_display_markdown(self) -> str:
        authors = ", ".join(self.authors) if self.authors else "_Unknown_"
        date = self.publication_date or "_Unknown_"
        heading = "Abstract" if self.summary_source == "abstract" else "Summary"
        return (
            f"## {self.title}\n\n"
            f"**Type:** {self.document_type.replace('_', ' ').title()}  \n"
            f"**Authors:** {authors}  \n"
            f"**Publication date:** {date}  \n"
            f"**Pages:** {self.page_count}  \n"
            f"**Confidence:** {self.confidence:.0%}  \n"
            f"**OCR used:** {'Yes' if self.used_ocr else 'No'}  \n\n"
            f"### {heading}\n\n{self.abstract_or_summary}"
        )


class BatchItemResult(BaseModel):
    source_path: str
    output_path: str | None = None
    success: bool
    summary: PDFSummary | None = None
    error: str | None = None


class BatchReport(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[BatchItemResult] = Field(default_factory=list)

    def to_display_markdown(self) -> str:
        lines = [
            f"**{self.succeeded}/{self.total}** succeeded · **{self.failed}** failed\n"
        ]
        for item in self.results:
            name = Path(item.source_path).name
            if item.success and item.summary:
                summary = item.summary
                lines.append(
                    f"### {name}\n"
                    f"**{summary.title}** · {summary.document_type.replace('_', ' ')}  \n"
                    f"{summary.abstract_or_summary}\n"
                )
            else:
                lines.append(f"### {name}\n**Failed:** {item.error}\n")
        return "\n".join(lines)
