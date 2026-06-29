from __future__ import annotations

import json
import logging
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from pdf_summarizer.analyze import check_ollama
from pdf_summarizer.batch import summarize_batch
from pdf_summarizer.config import load_config
from pdf_summarizer.ocr_setup import find_tesseract
from pdf_summarizer.pipeline import summarize_pdf

app = typer.Typer(
    name="pdf-summarizer",
    help="Offline PDF summarizer using a local Ollama model.",
    no_args_is_help=True,
)
console = Console()
logger = logging.getLogger(__name__)

MODEL_CHOICES = [
    "qwen2.5:0.5b",
    "llama3.2:1b",
    "phi3:mini",
]


@app.command("check")
def check(
    model: str | None = typer.Option(None, "--model", "-m", help="Ollama model to verify."),
) -> None:
    """Verify Ollama is running and the model is available."""
    cfg = load_config()
    if model:
        cfg.ollama.model = model
    error = check_ollama(cfg.ollama)
    if error:
        console.print(f"[red]Not ready:[/red] {error}")
        raise typer.Exit(code=1)
    console.print(
        f"[green]Ready.[/green] Ollama at {cfg.ollama.host} with model [bold]{cfg.ollama.model}[/bold]."
    )

    tesseract = find_tesseract(cfg.extraction.tesseract_cmd)
    if tesseract:
        console.print(f"[green]Tesseract:[/green] {tesseract}")
    else:
        console.print(
            "[yellow]Tesseract:[/yellow] not found (optional; needed for scanned PDFs)"
        )


@app.command("summarize")
def summarize(
    pdf: Path = typer.Argument(..., exists=True, readable=True, help="Path to PDF file."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write JSON result to file."),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model."),
    ocr: bool = typer.Option(False, "--ocr", help="Force OCR (slow; for scanned PDFs)."),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Only print JSON."),
) -> None:
    """Summarize a single PDF."""
    try:
        result = summarize_pdf(pdf, force_ocr=ocr, model=model)
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    payload = result.model_dump()
    if output:
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        if not quiet:
            console.print(f"[green]Saved[/green] {output}")

    if quiet:
        console.print(json.dumps(payload, ensure_ascii=False))
    else:
        console.print(Panel(result.to_display_markdown(), title="PDF Summary", expand=False))


@app.command("batch")
def batch(
    input_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Folder of PDF files."),
    output_dir: Path = typer.Argument(..., help="Folder for JSON results."),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model."),
    ocr: bool = typer.Option(False, "--ocr", help="Force OCR on all pages (slow)."),
    recursive: bool = typer.Option(
        False, "--recursive", "-r", help="Include PDFs in subfolders."
    ),
    fail_fast: bool = typer.Option(
        False, "--fail-fast", help="Stop on the first failed PDF."
    ),
) -> None:
    """Summarize all PDFs in a folder."""
    try:
        report = summarize_batch(
            input_dir,
            output_dir,
            model=model,
            force_ocr=ocr,
            recursive=recursive,
            fail_fast=fail_fast,
        )
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(
        f"[green]Done.[/green] {report.succeeded}/{report.total} succeeded, "
        f"{report.failed} failed."
    )
    console.print(f"Results saved to [bold]{output_dir.resolve()}[/bold]")
    console.print(f"Batch report: [bold]{output_dir.resolve() / 'batch_report.json'}[/bold]")

    if report.failed:
        console.print("\n[yellow]Failed files:[/yellow]")
        for item in report.results:
            if not item.success:
                console.print(f"  - {item.source_path}: {item.error}")
        raise typer.Exit(code=1)


@app.command("serve")
def serve(
    host: str | None = typer.Option(None, "--host", help="Web UI host."),
    port: int | None = typer.Option(None, "--port", "-p", help="Web UI port."),
) -> None:
    """Launch the Gradio web interface."""
    from pdf_summarizer.webui import launch

    cfg = load_config()
    launch(
        host=host or cfg.webui.host,
        port=port or cfg.webui.port,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    app()


if __name__ == "__main__":
    main()
