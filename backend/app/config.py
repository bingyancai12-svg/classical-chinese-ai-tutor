"""Configuration management with unified profile presets and optional dotenv loading."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
THEMES_DIR = PROJECT_ROOT / "themes"
DATA_DIR = PROJECT_ROOT / "backend" / "data"

LLMProfile = Literal["mock", "ollama", "uedu"]

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
DEFAULT_OLLAMA_MODEL = "qwen2.5:3b"
DEFAULT_UEDU_BASE_URL = "https://code.uedu.tw/v1"
DEFAULT_UEDU_MODEL = "uedu-code"


def has_valid_api_key(api_key: str) -> bool:
    cleaned = api_key.strip()
    return bool(cleaned and cleaned != "your_uedu_api_key_here")


def is_ollama_url(base_url: str) -> bool:
    lowered = base_url.lower()
    return "11434" in lowered or "ollama" in lowered


@dataclass(frozen=True)
class Settings:
    llm_mode: str
    uedu_base_url: str
    uedu_model: str
    uedu_api_key: str
    themes_dir: Path
    db_path: Path
    context_segment_limit: int = 24
    llm_profile: LLMProfile = "mock"
    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    ollama_model: str = DEFAULT_OLLAMA_MODEL
    uedu_key_source: Literal["env", "runtime", "none"] = "none"

    @property
    def has_uedu_api_key(self) -> bool:
        return has_valid_api_key(self.uedu_api_key)

    @property
    def active_base_url(self) -> str:
        if self.llm_mode == "mock" or self.llm_profile == "mock":
            return ""
        if self.llm_profile == "ollama":
            return self.ollama_base_url
        return self.uedu_base_url

    @property
    def active_model(self) -> str:
        if self.llm_mode == "mock" or self.llm_profile == "mock":
            return "mock"
        if self.llm_profile == "ollama":
            return self.ollama_model
        return self.uedu_model

    @property
    def active_api_key(self) -> str:
        if self.llm_mode == "mock" or self.llm_profile == "mock":
            return ""
        if self.llm_profile == "ollama":
            return "ollama"
        return self.uedu_api_key

    def with_runtime_llm(
        self,
        *,
        llm_profile: LLMProfile,
        ollama_base_url: str | None = None,
        ollama_model: str | None = None,
        uedu_base_url: str | None = None,
        uedu_model: str | None = None,
        uedu_api_key: str | None = None,
    ) -> Settings:
        """Return a new Settings instance with updated runtime LLM configuration."""
        next_ollama_url = (ollama_base_url or self.ollama_base_url).strip() or DEFAULT_OLLAMA_BASE_URL
        next_ollama_model = (ollama_model or self.ollama_model).strip() or DEFAULT_OLLAMA_MODEL
        next_uedu_url = (uedu_base_url or self.uedu_base_url).strip() or DEFAULT_UEDU_BASE_URL
        next_uedu_model = (uedu_model or self.uedu_model).strip() or DEFAULT_UEDU_MODEL

        next_uedu_key = self.uedu_api_key
        next_key_source = self.uedu_key_source
        if uedu_api_key is not None and uedu_api_key.strip():
            next_uedu_key = uedu_api_key.strip()
            next_key_source = "runtime" if has_valid_api_key(next_uedu_key) else "none"

        if llm_profile == "uedu" and not has_valid_api_key(next_uedu_key):
            raise ValueError("切換至「學校 Uedu API」需要有效的 API Key（請於 .env 設定或在此輸入臨時金鑰）。")

        next_mode = "mock" if llm_profile == "mock" else "live"
        return replace(
            self,
            llm_mode=next_mode,
            llm_profile=llm_profile,
            ollama_base_url=next_ollama_url,
            ollama_model=next_ollama_model,
            uedu_base_url=next_uedu_url,
            uedu_model=next_uedu_model,
            uedu_api_key=next_uedu_key,
            uedu_key_source=next_key_source,
        )


def get_settings() -> Settings:
    """Build runtime settings from unified LLM_PROFILE or legacy env vars.

    Priority:
    1. Explicit LLM_PROFILE in {"mock", "ollama", "uedu"}
    2. Legacy LLM_MODE + UEDU_* variables (when LLM_PROFILE is unset or "auto")
    Note: Setting SKIP_DOTENV=1 prevents reading .env (used during offline mock verification).
    """
    if os.getenv("SKIP_DOTENV", "0") != "1":
        env_file = PROJECT_ROOT / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)

    raw_profile = os.getenv("LLM_PROFILE", "auto").strip().lower()
    raw_mode = os.getenv("LLM_MODE", "mock").strip().lower()
    uedu_url = os.getenv("UEDU_BASE_URL", DEFAULT_UEDU_BASE_URL).strip() or DEFAULT_UEDU_BASE_URL
    uedu_model = os.getenv("UEDU_MODEL", DEFAULT_UEDU_MODEL).strip() or DEFAULT_UEDU_MODEL
    uedu_key = os.getenv("UEDU_API_KEY", "").strip()

    # Keep dedicated Ollama defaults separate from Uedu config unless legacy UEDU_BASE_URL targets Ollama
    default_ol_url = uedu_url if is_ollama_url(uedu_url) else DEFAULT_OLLAMA_BASE_URL
    default_ol_model = uedu_model if is_ollama_url(uedu_url) else DEFAULT_OLLAMA_MODEL
    ollama_url = os.getenv("OLLAMA_BASE_URL", default_ol_url).strip() or DEFAULT_OLLAMA_BASE_URL
    ollama_model = os.getenv("OLLAMA_MODEL", default_ol_model).strip() or DEFAULT_OLLAMA_MODEL

    key_valid = has_valid_api_key(uedu_key)
    key_source: Literal["env", "runtime", "none"] = "env" if key_valid else "none"

    resolved_profile: LLMProfile
    resolved_mode: str

    if raw_profile == "mock":
        resolved_profile = "mock"
        resolved_mode = "mock"
    elif raw_profile == "ollama":
        resolved_profile = "ollama"
        resolved_mode = "live"
    elif raw_profile == "uedu":
        if is_ollama_url(uedu_url):
            uedu_url = DEFAULT_UEDU_BASE_URL
        if key_valid:
            resolved_profile = "uedu"
            resolved_mode = "live"
        else:
            resolved_profile = "mock"
            resolved_mode = "mock"
    else:
        # Legacy auto-detection mode preserving existing LLM_MODE / UEDU_* workflows
        if raw_mode == "live" and is_ollama_url(uedu_url):
            resolved_profile = "ollama"
            resolved_mode = "live"
            uedu_url = DEFAULT_UEDU_BASE_URL
            uedu_model = DEFAULT_UEDU_MODEL
            uedu_key = ""
            key_source = "none"
        elif raw_mode == "live" and key_valid:
            resolved_profile = "uedu"
            resolved_mode = "live"
        else:
            resolved_profile = "mock"
            resolved_mode = "mock"

    db_path = Path(os.getenv("APP_DB_PATH", str(DATA_DIR / "app.db")))
    themes_dir = Path(os.getenv("THEMES_DIR", str(THEMES_DIR)))

    return Settings(
        llm_mode=resolved_mode,
        uedu_base_url=uedu_url,
        uedu_model=uedu_model,
        uedu_api_key=uedu_key,
        themes_dir=themes_dir,
        db_path=db_path,
        llm_profile=resolved_profile,
        ollama_base_url=ollama_url,
        ollama_model=ollama_model,
        uedu_key_source=key_source,
    )
