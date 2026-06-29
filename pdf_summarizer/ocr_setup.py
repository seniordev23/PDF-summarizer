from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

_TESSERACT_CONFIGURED = False

WINDOWS_TESSERACT_PATHS = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)

INSTALL_HINT = (
    "Tesseract OCR is not installed or not on PATH.\n"
    "Windows: download from https://github.com/UB-Mannheim/tesseract/wiki\n"
    "After install, either add Tesseract to PATH or set in config.yaml:\n"
    "  extraction:\n"
    "    tesseract_cmd: C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
)


class TesseractNotInstalledError(RuntimeError):
    """Raised when OCR is required but Tesseract is unavailable."""


def find_tesseract(custom_cmd: str | None = None) -> str | None:
    if custom_cmd:
        path = Path(custom_cmd)
        if path.is_file():
            return str(path)
        return None

    env_cmd = os.environ.get("TESSERACT_CMD")
    if env_cmd and Path(env_cmd).is_file():
        return env_cmd

    found = shutil.which("tesseract")
    if found:
        return found

    for candidate in WINDOWS_TESSERACT_PATHS:
        if candidate.is_file():
            return str(candidate)

    return None


def configure_tesseract(custom_cmd: str | None = None) -> str:
    global _TESSERACT_CONFIGURED

    path = find_tesseract(custom_cmd)
    if not path:
        raise TesseractNotInstalledError(INSTALL_HINT)

    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = path
    _TESSERACT_CONFIGURED = True
    logger.debug("Using Tesseract at %s", path)
    return path


def is_tesseract_available(custom_cmd: str | None = None) -> bool:
    return find_tesseract(custom_cmd) is not None


def ensure_tesseract(custom_cmd: str | None = None) -> None:
    if not _TESSERACT_CONFIGURED:
        configure_tesseract(custom_cmd)
