"""Unified backend server launcher supporting single --profile flag for mock, ollama, uedu, or auto."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="啟動 AI 文學角色互動學習系統後端（統一支援 mock / ollama / uedu 設定）"
    )
    parser.add_argument(
        "--profile",
        choices=["auto", "ollama", "uedu", "mock"],
        default=None,
        help="覆寫預設 LLM 引擎模式（ollama / uedu / mock / auto）；未指定時依 .env 與環境變數設定",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="可選：覆寫啟動模型名稱（例如 qwen2.5:3b 或 uedu-code）",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="可選：覆寫 API Base URL",
    )
    parser.add_argument("--host", default="127.0.0.1", help="監聽位址（預設 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8000, help="監聽埠號（預設 8000）")
    parser.add_argument("--reload", action="store_true", help="啟用程式碼熱重載（開發用）")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    # Only override LLM_PROFILE when explicitly passed via CLI; otherwise let config.get_settings() load .env
    if args.profile:
        os.environ["LLM_PROFILE"] = args.profile

    if args.model or args.base_url:
        from app.config import get_settings

        target_profile = args.profile or get_settings().llm_profile
        if args.model:
            os.environ["OLLAMA_MODEL" if target_profile == "ollama" else "UEDU_MODEL"] = args.model
        if args.base_url:
            os.environ["OLLAMA_BASE_URL" if target_profile == "ollama" else "UEDU_BASE_URL"] = args.base_url

    uvicorn.run(
        "app.main:app",
        app_dir=str(BACKEND_DIR),
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
