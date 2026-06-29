from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class OllamaConfig(BaseModel):
    model: str = "llama3.2:1b"
    host: str = "http://127.0.0.1:11434"
    timeout_seconds: int = 120


class ExtractionConfig(BaseModel):
    min_chars_per_page: int = 40
    max_pages_for_analysis: int = 25
    max_chars_for_llm: int = 8000
    ocr_dpi: int = 150
    max_summary_sentences: int = 5
    tesseract_cmd: str | None = None


class WebUIConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 7860


class AppConfig(BaseModel):
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig)
    webui: WebUIConfig = Field(default_factory=WebUIConfig)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PDF_SUMMARIZER_", extra="ignore")

    config_path: Path = Path("config.yaml")


def load_config(path: Path | None = None) -> AppConfig:
    config_path = path or Settings().config_path
    if not config_path.exists():
        return AppConfig()

    with config_path.open(encoding="utf-8") as handle:
        raw: dict[str, Any] = yaml.safe_load(handle) or {}

    return AppConfig.model_validate(raw)
