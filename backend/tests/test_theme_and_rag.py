"""Tests for theme schema validation, optional KG tiering, and structure-aware RAG."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import PROJECT_ROOT
from app.models.theme import ThemePack
from app.services.theme_loader import ThemeRegistry


def test_hongmenyan_theme_loads_and_has_five_acts() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    pack = registry.get_theme("hongmenyan")
    assert pack.title == "鴻門宴"
    assert len(pack.acts) == 5
    assert len(pack.characters) == 6
    assert pack.knowledge_graph is not None
    assert len(pack.knowledge_graph.relations) >= 6


def test_minimal_theme_without_kg_loads_cleanly(tmp_path: Path) -> None:
    template_raw = json.loads(
        (PROJECT_ROOT / "themes" / "_template" / "theme.template.json").read_text(encoding="utf-8")
    )
    sample_dir = tmp_path / "sample_no_kg"
    sample_dir.mkdir()
    (sample_dir / "theme.json").write_text(
        json.dumps(template_raw, ensure_ascii=False), encoding="utf-8"
    )
    registry = ThemeRegistry(tmp_path)
    pack = registry.get_theme("sample_theme")
    assert pack.knowledge_graph is None
    ep = registry.build_epistemic_context(pack, act_number=1, character_id="char_a", query="原文")
    assert len(ep.visible_segments) == 1
    assert ep.visible_relations == []


def test_commentary_requires_non_empty_source() -> None:
    template_raw = json.loads(
        (PROJECT_ROOT / "themes" / "_template" / "theme.template.json").read_text(encoding="utf-8")
    )
    template_raw["acts"][0]["segments"][0]["commentary"] = {
        "content": "無出處賞析應被拒",
        "source": " ",
    }
    with pytest.raises(ValidationError):
        ThemePack.model_validate(template_raw)


def test_epistemic_context_hides_future_acts_and_xiangbo_secret() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    pack = registry.get_theme("hongmenyan")

    # Act 1 Xiangyu must NOT see Act 2+ segments or Xiangbo's secret night visit
    ep_act1 = registry.build_epistemic_context(pack, act_number=1, character_id="xiangyu")
    visible_ids_1 = {s.id for s in ep_act1.visible_segments}
    assert all(sid.startswith("HMY-1-") for sid in visible_ids_1)
    assert all(r.appear_act <= 1 for r in ep_act1.visible_relations)
    assert any(sp.id == "sp_xiangbo_secret_visit" for sp in ep_act1.forbidden_spoilers)

    # Act 2 Xiangbo CAN see secret visit; Act 2 Xiangyu STILL CANNOT see secret visit
    ep_act2_bo = registry.build_epistemic_context(pack, act_number=2, character_id="xiangbo")
    ep_act2_yu = registry.build_epistemic_context(pack, act_number=2, character_id="xiangyu")
    assert not any(sp.id == "sp_xiangbo_secret_visit" for sp in ep_act2_bo.forbidden_spoilers)
    assert any(sp.id == "sp_xiangbo_secret_visit" for sp in ep_act2_yu.forbidden_spoilers)
    assert any(r.id == "rel_xiangbo_zhangliang_secret" for r in ep_act2_bo.visible_relations)
    assert not any(r.id == "rel_xiangbo_zhangliang_secret" for r in ep_act2_yu.visible_relations)


def test_structure_aware_bm25_rag_never_splits_classical_sentences() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes", context_segment_limit=4)
    pack = registry.get_theme("hongmenyan")
    ep = registry.build_epistemic_context(
        pack, act_number=5, character_id="liubang", query="人方為刀俎 我為魚肉"
    )
    assert ep.retrieval_strategy == "structure_aware_segment_bm25_rag"
    assert len(ep.retrieved_segments) == 6
    all_texts = {s.classical_text for a in pack.acts for s in a.segments}
    for seg in ep.retrieved_segments:
        assert seg.classical_text in all_texts
    assert any("HMY-5-01" == s.id for s in ep.retrieved_segments)
