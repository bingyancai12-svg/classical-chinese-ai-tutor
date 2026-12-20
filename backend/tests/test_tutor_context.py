"""Tests for tutor context (history acts + current act source text) and per-act tutor conversation isolation."""

from __future__ import annotations

import asyncio

from app.config import PROJECT_ROOT, Settings
from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.llm_client import (
    TUTOR_OUT_OF_SCOPE_REPLY,
    MockLLMProvider,
    OpenAIUeduProvider,
    TutorDraft,
)
from app.services.orchestrator import OrchestratorService
from app.services.storage import DEFAULT_PROFILE_ID, StorageService
from app.services.theme_loader import EpistemicContext, ThemeRegistry


def test_build_tutor_context_includes_prior_acts_source_text() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    theme = registry.get_theme("hongmenyan")

    ctx = registry.build_tutor_context(theme, 3, "項伯為何夜見張良？")

    assert ctx.character_id == "tutor"
    assert ctx.known_facts == []
    assert ctx.forbidden_spoilers == []
    visible_acts = {ctx.segment_act_map[s.id] for s in ctx.visible_segments}
    assert visible_acts == {1, 2, 3}
    expected_ids = [seg.id for act in theme.acts[:3] for seg in act.segments]
    assert [s.id for s in ctx.visible_segments] == expected_ids


class CapturingTutorLLM(MockLLMProvider):
    """Records history and faq_context kwargs passed into generate_tutor_reply on every call."""

    def __init__(self) -> None:
        self.captured_histories: list[list[dict]] = []
        self.captured_faqs: list[str | None] = []

    async def generate_tutor_reply(
        self,
        theme: ThemePack,
        act: Act,
        epistemic: EpistemicContext,
        question: str,
        quiz_context: str | None = None,
        history: list[dict] | None = None,
        faq_context: str | None = None,
    ) -> TutorDraft:
        self.captured_histories.append(list(history or []))
        self.captured_faqs.append(faq_context)
        return await super().generate_tutor_reply(
            theme=theme,
            act=act,
            epistemic=epistemic,
            question=question,
            quiz_context=quiz_context,
            history=history,
            faq_context=faq_context,
        )


def test_tutor_history_is_isolated_to_current_act(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    llm = CapturingTutorLLM()
    orch = OrchestratorService(registry=registry, storage=storage, llm=llm)

    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 1, "「一詞多義」要怎麼整理？"))
    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 1, "還有其他字詞考點嗎？"))
    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 2, "樊增為何反對入關中稱王？"))

    assert len(llm.captured_histories) == 3
    assert llm.captured_histories[0] == []
    assert [m["role"] for m in llm.captured_histories[1]] == ["user", "assistant"]
    assert llm.captured_histories[1][0]["content"] == "「一詞多義」要怎麼整理？"
    assert llm.captured_histories[2] == []


def test_tutor_prompt_contains_scope_limit_and_refusal_constant() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    theme = registry.get_theme("hongmenyan")
    act = theme.acts[0]
    epistemic = registry.build_tutor_context(theme, 1, "這題答案是什麼？")

    captured_prompts: list[str] = []
    provider = OpenAIUeduProvider(
        api_key="test-key",
        base_url="http://localhost:11434/v1",
        model="mock-model",
    )

    async def fake_chat_json(system_prompt: str, user_prompt: str, temperature: float = 0.2, **_: object) -> dict:
        captured_prompts.append(system_prompt)
        return {"reply": TUTOR_OUT_OF_SCOPE_REPLY, "cited_segment_ids": []}

    provider._chat_json = fake_chat_json  # type: ignore[method-assign]

    asyncio.run(
        provider.generate_tutor_reply(
            theme=theme,
            act=act,
            epistemic=epistemic,
            question="今天天氣如何？",
            faq_context="- [CEEC-115-Q4] 題目：測試題\n  正解：B\n  解析：測試解析",
        )
    )

    assert len(captured_prompts) == 1
    assert "範疇限制" in captured_prompts[0]
    assert TUTOR_OUT_OF_SCOPE_REPLY in captured_prompts[0]
    assert "CEEC-115-Q4" in captured_prompts[0]
    assert "已解鎖學測檢核與自編題 FAQ" in captured_prompts[0]


def test_tutor_faq_unlocks_at_act5_and_persists_when_switching_back(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    llm = CapturingTutorLLM()
    orch = OrchestratorService(registry=registry, storage=storage, llm=llm)

    # Before reaching Act 5, FAQ is locked
    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 1, "第 4 題怎麼解？"))
    assert llm.captured_faqs[0] is None

    # Switch to free mode and visit Act 5 -> free_highest_unlocked_act becomes 5
    storage.update_study_mode(DEFAULT_PROFILE_ID, "free")
    orch.advance_act(DEFAULT_PROFILE_ID, "hongmenyan", 5)

    # In Act 5, FAQ is unlocked
    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 5, "第 4 題怎麼解？"))
    assert llm.captured_faqs[1] is not None
    assert "CEEC-115-Q4" in llm.captured_faqs[1]
    assert "HMY-Q-4-1" in llm.captured_faqs[1]

    # Switching back to Act 1 does NOT re-lock FAQ
    orch.advance_act(DEFAULT_PROFILE_ID, "hongmenyan", 1)
    asyncio.run(orch.chat_with_tutor(DEFAULT_PROFILE_ID, "hongmenyan", 1, "再問一次第 4 題"))
    assert llm.captured_faqs[2] is not None
    assert "CEEC-115-Q4" in llm.captured_faqs[2]