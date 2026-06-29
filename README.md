# Offline PDF Summarizer

An offline Python tool that reads PDF documents and extracts structured information using a local LLM (via [Ollama](https://ollama.com)). No cloud API keys or internet connection required after setup.

**Outputs:** title, abstract/summary (up to 5 sentences), publication date, document type (paper, journal article, book, report, thesis, slides, etc.), and authors.

Designed to run on a normal PC with **8 GB RAM** and **CPU-only** inference. Includes a **CLI** and a simple **Gradio Web UI**.

---

## Features

- Text extraction from digital PDFs (PyMuPDF)
- Optional OCR for scanned/image PDFs (Tesseract)
- Heuristic document-type detection + LLM refinement
- Automatic Abstract section detection when present
- JSON and Markdown output
- Configurable model and extraction limits in `config.yaml`

---

## Requirements

### Hardware

| RAM | Recommended model |
|-----|-------------------|
| 8 GB | `qwen2.5:0.5b` or `llama3.2:1b` |
| 16 GB+ | `phi3:mini` or larger |

CPU-only inference works; a GPU is optional and speeds up the LLM step.

### Software

- **Python 3.10+**
- **[Ollama](https://ollama.com)** — local LLM runtime
- **[Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki)** — only needed for scanned PDFs (`--ocr`)

---

## Installation

### 1. Clone or open this project

```powershell
cd E:\MyProjects\20260521_AI_Research\PDF_summarizer\code
```

### 2. Install Python dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Install and start Ollama

1. Download and install Ollama from [ollama.com](https://ollama.com).
2. Pull a small model (pick one):

```powershell
# Fastest — best for 8 GB RAM
ollama pull qwen2.5:0.5b

# Default in config.yaml — good balance
ollama pull llama3.2:1b
```

3. Verify the setup:

```powershell
python main.py check
```

### 4. (Optional) Install Tesseract for scanned PDFs

Download the Windows installer from the [UB Mannheim Tesseract wiki](https://github.com/UB-Mannheim/tesseract/wiki).

If `tesseract` is not on your `PATH`, set the full path in `config.yaml`:

```yaml
extraction:
  tesseract_cmd: C:\Program Files\Tesseract-OCR\tesseract.exe
```

---

## Quick start

### CLI

Summarize a single PDF:

```powershell
python main.py summarize "C:\path\to\document.pdf"
```

Save result as JSON:

```powershell
python main.py summarize document.pdf -o result.json
```

Use OCR for scanned PDFs:

```powershell
python main.py summarize scanned.pdf --ocr
```

Use the fastest model:

```powershell
python main.py summarize document.pdf --model qwen2.5:0.5b
```

Summarize all PDFs in a folder:

```powershell
python main.py batch .\pdfs\ .\results\
python main.py batch .\pdfs\ .\results\ --recursive --ocr
```

Each PDF is saved as `<filename>.json` in the output folder, plus a combined `batch_report.json`.

### Web UI

```powershell
python main.py serve
```

Open **http://127.0.0.1:7860** in your browser.

- **Single PDF** tab — upload one file and view the summary.
- **Batch PDFs** tab — upload multiple PDFs, track progress, view all summaries, and download a ZIP of JSON results.

Custom host/port:

```powershell
python main.py serve --host 127.0.0.1 --port 8080
```

---

## CLI reference

| Command | Description |
|---------|-------------|
| `python main.py check` | Verify Ollama is running and the model is installed |
| `python main.py summarize <pdf>` | Summarize one PDF |
| `python main.py batch <input_dir> <output_dir>` | Summarize all PDFs in a folder |
| `python main.py serve` | Launch the Gradio web interface |

### `summarize` options

| Option | Description |
|--------|-------------|
| `-o`, `--output` | Write JSON result to a file |
| `-m`, `--model` | Override Ollama model (e.g. `qwen2.5:0.5b`) |
| `--ocr` | Force OCR on all pages (slow; for scanned PDFs) |
| `-q`, `--quiet` | Print only JSON to stdout |

### `batch` options

| Option | Description |
|--------|-------------|
| `-m`, `--model` | Override Ollama model (e.g. `qwen2.5:0.5b`) |
| `--ocr` | Force OCR on all pages (slow; for scanned PDFs) |
| `-r`, `--recursive` | Include PDFs in subfolders |
| `--fail-fast` | Stop on the first failed PDF (default: continue) |

---

## Configuration

Edit `config.yaml` to change defaults:

```yaml
ollama:
  model: llama3.2:1b          # change to qwen2.5:0.5b for max speed
  host: http://127.0.0.1:11434
  timeout_seconds: 120

extraction:
  min_chars_per_page: 40    # below this, OCR is attempted
  max_pages_for_analysis: 25
  max_chars_for_llm: 8000
  ocr_dpi: 150              # lower = faster OCR, less accurate
  max_summary_sentences: 5  # summary length cap

webui:
  host: 127.0.0.1
  port: 7860
```

---

## Output format

Results are returned as JSON with this structure:

```json
{
  "title": "Example Paper Title",
  "abstract_or_summary": "A concise 5-sentence summary of the document...",
  "publication_date": "2023",
  "document_type": "paper",
  "authors": ["Jane Doe", "John Smith"],
  "confidence": 0.85,
  "page_count": 12,
  "used_ocr": false,
  "source_metadata": {},
  "heuristic_doc_type": "paper"
}
```

**Document types:** `paper`, `journal_article`, `book`, `report`, `thesis`, `slides`, `other`

---

## Project structure

```
code/
├── main.py                 # Entry point
├── config.yaml             # App configuration
├── requirements.txt
├── README.md
└── pdf_summarizer/
    ├── cli.py              # Typer CLI (check, summarize, batch, serve)
    ├── batch.py            # Batch folder processing
    ├── webui.py            # Gradio web interface
    ├── pipeline.py         # End-to-end orchestration
    ├── ingest.py           # PDF metadata
    ├── extract.py          # Text extraction + OCR
    ├── preprocess.py       # Cleaning, heuristics, abstract detection
    ├── analyze.py          # Ollama structured extraction
    ├── models.py           # Pydantic output schema
    └── config.py           # Config loader
```

---

## How it works

1. **Ingest** — read PDF metadata (title, author, dates).
2. **Extract** — pull text per page; run OCR on pages with little or no text.
3. **Preprocess** — normalize text, detect Abstract section, guess document type.
4. **Analyze** — send a trimmed excerpt to the local Ollama model; receive structured JSON.
5. **Output** — display Markdown in the terminal/UI and optional JSON export.

---

## Performance expectations (8 GB RAM, CPU)

| Scenario | Typical time |
|----------|--------------|
| Digital PDF + `qwen2.5:0.5b` | ~15–45 s |
| Digital PDF + `llama3.2:1b` | ~30–90 s |
| Scanned PDF with `--ocr` | Several minutes |

---

## Troubleshooting

**`Cannot reach Ollama`**
- Ensure Ollama is installed and running (`ollama serve` or start the Ollama app).

**`Model 'llama3.2:1b' not found`**
- Run `ollama pull llama3.2:1b` (or the model name in your config).

**`No text could be extracted` / `TesseractNotFoundError`**
- The PDF may be scanned or use fonts that need OCR.
- Install Tesseract (see [Installation](#4-optional-install-tesseract-for-scanned-pdfs)).
- If installed but not on PATH, set `tesseract_cmd` in `config.yaml`.
- Retry with `--ocr` after Tesseract is configured.

**OCR is very slow**
- Expected on CPU-only machines. Lower `ocr_dpi` in `config.yaml` or analyze fewer pages via `max_pages_for_analysis`.

**Wrong publication date**
- PDF file metadata often reflects scan/upload date, not publication date. The LLM infers from document text when possible.

---

## Limitations

- Password-protected PDFs are not supported unless decrypted first.
- Heavy reliance on OCR reduces summary quality for poor scans.
- Very long books are only partially analyzed (first N pages by config).
- Figures, tables, and purely visual content are not interpreted (text-only pipeline).

---

## License

Add your license here if distributing this project.
