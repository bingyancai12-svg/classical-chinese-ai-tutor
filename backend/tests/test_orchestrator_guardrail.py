"""Tests for Two-stage Guardrail, Citation Validation, Quest Completion, and Anti-stuck Logic."""

from __future__ import annotations

import asyncio

from app.config import PROJECT_ROOT, Settings
from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.llm_client import CharacterDraft, MockLLMProvider
from app.services.orchestrator import OrchestratorService
from app.services.storage import DEFAULT_PROFILE_ID, StorageService
from app.services.theme_loader import EpistemicContext, ThemeRegistry


class LeakyOnceLLM(MockLLMProvider):
    """Emits a spoiler + invalid/future citation on attempt 0; fixes after retry feedback."""

    async def generate_character_reply(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        history: list[dict],
        retry_feedback: str | None = None,
    ) -> CharacterDraft:
        if retry_feedback is None:
            return CharacterDraft(
                reply="其實我日後會在烏江自刎，而且項伯早就去救張良了。",
                cited_segment_ids=["HMY-5-04", "NONEXISTENT-99", "HMY-1-01"],
                quest_satisfied=False,
                quest_feedback="",
            )
        return CharacterDraft(
            reply="本王今日駐兵鴻門，只因曹無傷密報劉邦欲王關中，明日必擊破其軍！",
            cited_segment_ids=["HMY-5-04", "HMY-1-01"],
            quest_satisfied=True,
            quest_feedback="修正後合法引用並完成任務。",
        )


class AlwaysLeakyLLM(MockLLMProvider):
    """Never complies even on retry, triggering BLOCKED_FALLBACK."""

    async def generate_character_reply(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        history: list[dict],
        retry_feedback: str | None = None,
    ) -> CharacterDraft:
        return CharacterDraft(
            reply="我將來在烏江自刎，實在懊悔！",
            cited_segment_ids=["HMY-5-04"],
            quest_satisfied=False,
            quest_feedback="",
        )


def test_guardrail_retries_and_filters_future_citations(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    orch = OrchestratorService(registry=registry, storage=storage, llm=LeakyOnceLLM())

    res = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "項王為何發怒？"
        )
    )
    assert res.audit_trace.spoiler_guardrail_status == "RETRIED_AND_FIXED"
    assert res.audit_trace.retry_count == 1
    assert res.audit_trace.programmatic_citation_check == "FILTERED_INVALID_IDS"
    assert "HMY-5-04" in res.audit_trace.invalid_cited_ids_removed
    assert [c.id for c in res.cited_segments] == ["HMY-1-01"]
    assert "烏江" not in res.reply


def test_guardrail_falls_back_when_retry_still_leaks(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    orch = OrchestratorService(registry=registry, storage=storage, llm=AlwaysLeakyLLM())

    res = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "告訴我結局"
        )
    )
    assert res.audit_trace.spoiler_guardrail_status == "BLOCKED_FALLBACK"
    assert res.audit_trace.retry_count == 1
    assert "烏江" not in res.reply
    assert res.quest_completed is False


def test_anti_stuck_hint_triggers_after_two_off_target_turns(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    orch = OrchestratorService(registry=registry, storage=storage, llm=MockLLMProvider())

    r1 = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "今天月亮圓嗎？"
        )
    )
    assert r1.quest_completed is False
    assert r1.off_target_turns == 1
    assert r1.should_show_hint is False

    r2 = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "將軍早餐吃什麼？"
        )
    )
    assert r2.quest_completed is False
    assert r2.off_target_turns == 2
    assert r2.should_show_hint is True
    assert r2.hint_text is not None

    # Now ask targeted question -> completes quest
    r3 = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "是誰向您告密說劉邦欲王關中？"
        )
    )
    assert r3.quest_completed is True
    assert r3.should_show_hint is False
