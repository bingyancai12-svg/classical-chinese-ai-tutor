"""AI-assisted Theme Pack draft authoring CLI for adding new literary works without code changes."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.models.theme import ThemePack
from app.services.llm_client import build_llm_provider


async def build_theme_draft(
    input_path: Path,
    theme_id: str,
    title: str,
    source_work: str,
    author: str,
    output_path: Path,
    profile: str,
    model: str | None = None,
    base_url: str | None = None,
) -> ThemePack:
    raw_text = input_path.read_text(encoding="utf-8")

    cfg = get_settings()
    target_profile = cfg.llm_profile if profile == "auto" else profile
    overrides: dict[str, str] = {}
    if target_profile == "ollama":
        if model:
            overrides["ollama_model"] = model
        if base_url:
            overrides["ollama_base_url"] = base_url
    elif target_profile == "uedu":
        if model:
            overrides["uedu_model"] = model
        if base_url:
            overrides["uedu_base_url"] = base_url

    if profile != "auto" or overrides:
        cfg = cfg.with_runtime_llm(llm_profile=target_profile, **overrides)

    llm = build_llm_provider(cfg)

    draft_dict = await llm.generate_theme_draft(
        theme_id=theme_id,
        title=title,
        raw_text=raw_text,
        source_work=source_work,
        author=author,
    )
    validated = ThemePack.model_validate(draft_dict)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(validated.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return validated


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a validated ThemePack JSON draft from raw classical text."
    )
    parser.add_argument("--input", type=Path, required=True, help="Path to raw classical text (.txt)")
    parser.add_argument("--theme-id", type=str, required=True, help="Slug ID e.g. chibifu")
    parser.add_argument("--title", type=str, required=True, help="Work title e.g. 赤壁賦")
    parser.add_argument("--source-work", type=str, default="古文選讀", help="Source collection")
    parser.add_argument("--author", type=str, default="待補作者", help="Author name")
    parser.add_argument("--output", type=Path, required=True, help="Output theme.json path")
    parser.add_argument(
        "--profile",
        choices=["auto", "ollama", "uedu", "mock"],
        default="auto",
        help="LLM profile to use (auto follows current .env / config)",
    )
    parser.add_argument("--model", type=str, default=None, help="Optional model override for ollama/uedu")
    parser.add_argument("--base-url", type=str, default=None, help="Optional base URL override for ollama/uedu")
    args = parser.parse_args()

    pack = asyncio.run(
        build_theme_draft(
            input_path=args.input,
            theme_id=args.theme_id,
            title=args.title,
            source_work=args.source_work,
            author=args.author,
            output_path=args.output,
            profile=args.profile,
            model=args.model,
            base_url=args.base_url,
        )
    )
    print(
        f"[DRAFT CREATED & VALIDATED] {args.output} "
        f"(acts={len(pack.acts)}, segments={sum(len(a.segments) for a in pack.acts)}). "
        "提醒：請人工審校白話語譯與測驗詳解後再投入教學。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
