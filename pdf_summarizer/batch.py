from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path

from pdf_summarizer.analyze import check_ollama
from pdf_summarizer.config import AppConfig, load_config
from pdf_summarizer.models import BatchItemResult, BatchReport
from pdf_summarizer.pipeline import summarize_pdf

logger = logging.getLogger(__name__)


def find_pdf_files(directory: Path, *, recursive: bool = False) -> list[Path]:
    if not directory.is_dir():
        raise NotADirectoryError(f"Not a directory: {directory}")

    pattern = "**/*.pdf" if recursive else "*.pdf"
    return sorted(path for path in directory.glob(pattern) if path.is_file())


def summarize_pdf_files(
    pdf_paths: list[Path | str],
    output_dir: Path | str | None = None,
    *,
    config: AppConfig | None = None,
    force_ocr: bool = False,
    model: str | None = None,
    fail_fast: bool = False,
    skip_ollama_check: bool = False,
    max_summary_sentences: int | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> BatchReport:
    """Summarize a list of PDF paths. Optionally write per-file JSON to output_dir."""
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

    paths = [Path(path) for path in pdf_paths]
    if not paths:
        raise ValueError("No PDF files provided.")

    target_dir = Path(output_dir) if output_dir else None
    if target_dir:
        target_dir.mkdir(parents=True, exist_ok=True)

    results: list[BatchItemResult] = []
    for index, pdf_path in enumerate(paths, start=1):
        if on_progress:
            on_progress(index - 1, len(paths), pdf_path.name)

        logger.info("Processing %s/%s: %s", index, len(paths), pdf_path.name)
        output_path = target_dir / f"{pdf_path.stem}.json" if target_dir else None

        try:
            summary = summarize_pdf(
                pdf_path,
                config=cfg,
                force_ocr=force_ocr,
                skip_ollama_check=True,
            )
            if output_path:
                output_path.write_text(
                    json.dumps(summary.model_dump(), indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            results.append(
                BatchItemResult(
                    source_path=str(pdf_path.resolve()),
                    output_path=str(output_path.resolve()) if output_path else None,
                    success=True,
                    summary=summary,
                )
            )
        except Exception as exc:
            logger.error("Failed on %s: %s", pdf_path.name, exc)
            results.append(
                BatchItemResult(
                    source_path=str(pdf_path.resolve()),
                    success=False,
                    error=str(exc),
                )
            )
            if fail_fast:
                break

    if on_progress:
        on_progress(len(paths), len(paths), "Done")

    succeeded = sum(1 for item in results if item.success)
    report = BatchReport(
        total=len(paths),
        succeeded=succeeded,
        failed=len(results) - succeeded,
        results=results,
    )

    if target_dir:
        report_path = target_dir / "batch_report.json"
        report_path.write_text(
            json.dumps(report.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    return report


def summarize_batch(
    input_dir: str | Path,
    output_dir: str | Path,
    *,
    config: AppConfig | None = None,
    recursive: bool = False,
    force_ocr: bool = False,
    model: str | None = None,
    fail_fast: bool = False,
    max_summary_sentences: int | None = None,
) -> BatchReport:
    source_dir = Path(input_dir)
    pdf_files = find_pdf_files(source_dir, recursive=recursive)
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {source_dir}")

    return summarize_pdf_files(
        pdf_files,
        output_dir,
        config=config,
        force_ocr=force_ocr,
        model=model,
        fail_fast=fail_fast,
        max_summary_sentences=max_summary_sentences,
    )
