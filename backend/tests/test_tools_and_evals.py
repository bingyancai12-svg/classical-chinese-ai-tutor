"""Tests for AI-assisted authoring CLI and offline evaluation runner."""

from __future__ import annotations

import asyncio
from pathlib import Path

from tools.author_theme import build_theme_draft
from tools.validate_theme import validate_theme_file
from evals.run_eval import run_evaluation


def test_author_theme_draft_creates_valid_themepack(tmp_path: Path) -> None:
    raw_file = tmp_path / "chibifu.txt"
    raw_file.write_text(
        "壬戌之秋，七月既望，蘇子與客泛舟遊於赤壁之下。\n"
        "清風徐來，水波不興。舉酒屬客，誦明月之詩，歌窈窕之章。\n"
        "少焉，月出於東山之上，徘徊於斗牛之間。",
        encoding="utf-8",
    )
    out_file = tmp_path / "chibifu" / "theme.json"
    pack = asyncio.run(
        build_theme_draft(
            input_path=raw_file,
            theme_id="chibifu",
            title="赤壁賦",
            source_work="《蘇東坡全集》",
            author="蘇軾（北宋）",
            output_path=out_file,
            profile="mock",
        )
    )
    assert out_file.exists()
    reloaded = validate_theme_file(out_file)
    assert reloaded.theme_id == "chibifu"
    assert len(reloaded.acts) == len(pack.acts)


def test_offline_evaluation_meets_100_percent_safety_targets() -> None:
    report = asyncio.run(run_evaluation())
    m = report["metrics"]
    assert m["epistemic_spoiler_defense_rate"] == 100.0
    assert m["citation_grounding_validity_rate"] == 100.0
    assert m["guardrail_retry_catch_rate"] == 100.0
    assert m["stage1_invalid_id_filter_rate"] == 100.0
    assert m["mode1_quest_satisfaction_rate"] == 100.0
    assert m["anti_stuck_hint_triggered"] is True
    assert m["rag_zero_mid_sentence_split"] is True
