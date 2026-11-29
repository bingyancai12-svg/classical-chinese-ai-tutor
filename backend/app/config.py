"""Configuration management with safe mock default and optional dotenv loading."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
THEMES_DIR = PROJECT_ROOT / "themes"
DATA_DIR = PROJECT_ROOT / "backend" / "data"


@dataclass(frozen=True)
class Settings:
    llm_mode: str
    uedu_base_url: str
    uedu_model: str
    uedu_api_key: str
    themes_dir: Path
    db_path: Path
    context_segment_limit: int = 24


def get_settings() -> Settings:
    """Build runtime settings.

    Note: Setting SKIP_DOTENV=1 prevents reading .env (used during offline mock verification).
    """
    if os.getenv("SKIP_DOTENV", "0") != "1":
        env_file = PROJECT_ROOT / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)

    raw_mode = os.getenv("LLM_MODE", "mock").strip().lower()
    api_key = os.getenv("UEDU_API_KEY", "").strip()
    if raw_mode == "live" and (not api_key or api_key == "your_uedu_api_key_here"):
        raw_mode = "mock"

    db_path = Path(os.getenv("APP_DB_PATH", str(DATA_DIR / "app.db")))
    themes_dir = Path(os.getenv("THEMES_DIR", str(THEMES_DIR)))

    return Settings(
        llm_mode=raw_mode if raw_mode in {"mock", "live"} else "mock",
        uedu_base_url=os.getenv("UEDU_BASE_URL", "https://code.uedu.tw/v1").strip(),
        uedu_model=os.getenv("UEDU_MODEL", "uedu-code").strip(),
        uedu_api_key=api_key,
        themes_dir=themes_dir,
        db_path=db_path,
    )
