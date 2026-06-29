from __future__ import annotations

import json
import tempfile
import warnings
import zipfile
from pathlib import Path

import gradio as gr
from starlette.exceptions import StarletteDeprecationWarning

from pdf_summarizer.batch import summarize_pdf_files
from pdf_summarizer.config import load_config
from pdf_summarizer.pipeline import summarize_pdf

MODEL_CHOICES = [
    "qwen2.5:0.5b",
    "llama3.2:1b",
    "phi3:mini",
]

MAX_SENTENCES = 15


def _pdf_path(file_obj) -> Path:
    return Path(file_obj if isinstance(file_obj, str) else file_obj.name)


def _sentence_count(value: float) -> int:
    return max(1, min(MAX_SENTENCES, int(value)))


def _run_summarize(
    file_obj,
    model: str,
    force_ocr: bool,
    max_sentences: float,
) -> tuple[str, str]:
    if file_obj is None:
        return "Upload a PDF file to begin.", "{}"

    try:
        result = summarize_pdf(
            _pdf_path(file_obj),
            model=model,
            force_ocr=force_ocr,
            max_summary_sentences=_sentence_count(max_sentences),
        )
        return result.to_display_markdown(), json.dumps(
            result.model_dump(), indent=2, ensure_ascii=False
        )
    except Exception as exc:
        return f"**Error:** {exc}", "{}"


def _create_results_zip(report, output_dir: Path) -> str | None:
    json_files = list(output_dir.glob("*.json"))
    if not json_files:
        return None

    zip_path = output_dir / "batch_results.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for json_file in json_files:
            archive.write(json_file, arcname=json_file.name)
    return str(zip_path)


def _run_batch(
    file_objs,
    model: str,
    force_ocr: bool,
    fail_fast: bool,
    max_sentences: float,
    progress: gr.Progress = gr.Progress(),
) -> tuple[str, str, str | None]:
    if not file_objs:
        return "Upload one or more PDF files to begin.", "{}", None

    paths = [_pdf_path(file_obj) for file_obj in file_objs]

    def on_progress(current: int, total: int, name: str) -> None:
        progress(current / max(total, 1), desc=f"Processing {name} ({current}/{total})")

    output_dir = Path(tempfile.mkdtemp(prefix="pdf_summarizer_batch_"))
    try:
        report = summarize_pdf_files(
            paths,
            output_dir,
            model=model,
            force_ocr=force_ocr,
            fail_fast=fail_fast,
            max_summary_sentences=_sentence_count(max_sentences),
            on_progress=on_progress,
        )
        zip_path = _create_results_zip(report, output_dir)
        return (
            report.to_display_markdown(),
            json.dumps(report.model_dump(), indent=2, ensure_ascii=False),
            zip_path,
        )
    except Exception as exc:
        return f"**Error:** {exc}", "{}", None


def build_ui() -> gr.Blocks:
    cfg = load_config()
    default_model = cfg.ollama.model if cfg.ollama.model in MODEL_CHOICES else MODEL_CHOICES[1]
    default_sentences = cfg.extraction.max_summary_sentences

    with gr.Blocks(title="PDF Summarizer") as demo:
        gr.Markdown(
            "# Offline PDF Summarizer\n"
            "Extract **title**, **abstract/summary**, **publication date**, and "
            "**document type** using a local Ollama model. Optimized for 8 GB RAM — "
            f"default model: `{default_model}`."
        )

        sentence_count = gr.Slider(
            minimum=1,
            maximum=MAX_SENTENCES,
            step=1,
            value=default_sentences,
            label="Summary sentence count",
            info=(
                "If the PDF has an Abstract, it is extracted and limited to this many sentences. "
                "Otherwise a new summary of this length is generated."
            ),
        )

        with gr.Tabs():
            with gr.Tab("Single PDF"):
                with gr.Row():
                    pdf_input = gr.File(label="PDF file", file_types=[".pdf"], type="filepath")
                    with gr.Column():
                        single_model = gr.Dropdown(
                            choices=MODEL_CHOICES,
                            value=default_model,
                            label="Ollama model",
                        )
                        single_ocr = gr.Checkbox(
                            label="Force OCR (scanned PDFs)",
                            value=False,
                        )
                        single_run_btn = gr.Button("Summarize", variant="primary")

                with gr.Row():
                    single_markdown = gr.Markdown(label="Summary")
                    single_json = gr.Code(label="JSON", language="json")

                single_run_btn.click(
                    fn=_run_summarize,
                    inputs=[pdf_input, single_model, single_ocr, sentence_count],
                    outputs=[single_markdown, single_json],
                )

            with gr.Tab("Batch PDFs"):
                gr.Markdown(
                    "Upload **multiple PDFs** at once. Each file is summarized in order. "
                    "Download a ZIP of all JSON results when finished."
                )
                with gr.Row():
                    batch_input = gr.File(
                        label="PDF files",
                        file_types=[".pdf"],
                        file_count="multiple",
                        type="filepath",
                    )
                    with gr.Column():
                        batch_model = gr.Dropdown(
                            choices=MODEL_CHOICES,
                            value=default_model,
                            label="Ollama model",
                        )
                        batch_ocr = gr.Checkbox(
                            label="Force OCR (scanned PDFs)",
                            value=False,
                        )
                        batch_fail_fast = gr.Checkbox(
                            label="Stop on first error",
                            value=False,
                        )
                        batch_run_btn = gr.Button("Summarize all", variant="primary")

                batch_markdown = gr.Markdown(label="Batch results")
                with gr.Row():
                    batch_json = gr.Code(label="Batch report (JSON)", language="json")
                    batch_download = gr.File(label="Download JSON results (ZIP)")

                batch_run_btn.click(
                    fn=_run_batch,
                    inputs=[
                        batch_input,
                        batch_model,
                        batch_ocr,
                        batch_fail_fast,
                        sentence_count,
                    ],
                    outputs=[batch_markdown, batch_json, batch_download],
                )

        gr.Markdown(
            "**Setup:** Install [Ollama](https://ollama.com), then run "
            f"`ollama pull {default_model}` before first use."
        )

    return demo


def launch(host: str = "127.0.0.1", port: int = 7860) -> None:
    # Harmless Gradio/Starlette warning until Gradio updates HTTP 422 constant.
    warnings.filterwarnings("ignore", category=StarletteDeprecationWarning)

    demo = build_ui()
    demo.launch(server_name=host, server_port=port, show_error=True)


if __name__ == "__main__":
    cfg = load_config()
    launch(host=cfg.webui.host, port=cfg.webui.port)
