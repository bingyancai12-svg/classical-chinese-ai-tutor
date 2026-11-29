"""Shared pytest fixtures ensuring complete isolation from .env and production SQLite."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["SKIP_DOTENV"] = "1"
os.environ["LLM_MODE"] = "mock"

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest
from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT, Settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        llm_mode="mock",
        uedu_base_url="https://code.uedu.tw/v1",
        uedu_model="uedu-code",
        uedu_api_key="",
        themes_dir=PROJECT_ROOT / "themes",
        db_path=tmp_path / "test.db",
        context_segment_limit=24,
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    app = create_app(settings=test_settings)
    with TestClient(app) as tc:
        yield tc
