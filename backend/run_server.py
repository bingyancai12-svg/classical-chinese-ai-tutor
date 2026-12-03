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
        default=os.getenv("LLM_PROFILE", "auto"),
        help="預設 LLM 引擎模式：ollama（本機 Ollama）、uedu（學校 .env API）、mock（離線模擬）、auto（依 .env 自動判斷）",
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
    os.environ["LLM_PROFILE"] = args.profile

    if args.model:
        if args.profile == "ollama":
            os.environ["OLLAMA_MODEL"] = args.model
        else:
            os.environ["UEDU_MODEL"] = args.model
    if args.base_url:
        if args.profile == "ollama":
            os.environ["OLLAMA_BASE_URL"] = args.base_url
        else:
            os.environ["UEDU_BASE_URL"] = args.base_url

    uvicorn.run(
        "app.main:app",
        app_dir=str(BACKEND_DIR),
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
