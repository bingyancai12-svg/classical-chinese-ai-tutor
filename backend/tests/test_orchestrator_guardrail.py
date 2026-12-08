"""Tests for Two-stage Guardrail, Citation Validation, Quest Completion, and Anti-stuck Logic."""

from __future__ import annotations

import asyncio
import json

from app.config import PROJECT_ROOT, Settings
from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.llm_client import (
    CharacterDraft,
    MockLLMProvider,
    OpenAIUeduProvider,
    _build_first_person_guidance,
    _extract_json_object,
    _sanitize_llm_reply,
)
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
            )
        return CharacterDraft(
            reply="本王今日駐兵鴻門，只因曹無傷密報劉邦欲王關中，明日必擊破其軍！",
            cited_segment_ids=["HMY-5-04", "HMY-1-01"],
            quest_satisfied=True,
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


class SimplifiedLeakyLLM(MockLLMProvider):
    """Emits Simplified Chinese spoiler keywords on attempt 0; fixes after retry feedback."""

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
                reply="其实日后刘邦会逃回霸上并诛杀曹无伤，我也将在乌江自刎。",
                cited_segment_ids=["HMY-1-01"],
                quest_satisfied=False,
            )
        return CharacterDraft(
            reply="本王此刻只問眼前之事，休得妄言無憑傳聞。",
            cited_segment_ids=["HMY-1-01"],
            quest_satisfied=False,
        )


class HistoryRecorderLLM(MockLLMProvider):
    """Records history passed to generate_character_reply across acts."""

    def __init__(self) -> None:
        self.recorded_histories: list[tuple[int, list[dict]]] = []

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
        self.recorded_histories.append((act.act_number, list(history)))
        return await super().generate_character_reply(
            theme, act, character, epistemic, student_message, history, retry_feedback
        )


def test_deterministic_guardrail_catches_simplified_spoilers(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    orch = OrchestratorService(registry=registry, storage=storage, llm=SimplifiedLeakyLLM())

    res = asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "xiangyu", "未來會如何？"
        )
    )
    assert res.audit_trace.spoiler_guardrail_status == "RETRIED_AND_FIXED"
    assert res.audit_trace.retry_count == 1
    assert "乌江" not in res.reply
    assert "劉邦" not in res.reply


def test_character_history_is_isolated_per_act(test_settings: Settings) -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    storage = StorageService(test_settings.db_path)
    llm = HistoryRecorderLLM()
    orch = OrchestratorService(registry=registry, storage=storage, llm=llm)

    storage.update_study_mode(DEFAULT_PROFILE_ID, "free")

    # Chat twice in Act 1 with Fan Zeng
    asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "fanzeng", "亞父為何主張急擊？"
        )
    )
    asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 1, "fanzeng", "天子氣是什麼意思？"
        )
    )
    # Second turn in Act 1 sees Act 1 history (user + assistant = 2 messages)
    assert llm.recorded_histories[-1][0] == 1
    assert len(llm.recorded_histories[-1][1]) == 2

    # Switch to Act 5 with Fan Zeng -> must NOT inherit Act 1 messages
    asyncio.run(
        orch.chat_with_character(
            DEFAULT_PROFILE_ID, "hongmenyan", 5, "fanzeng", "亞父為何怒砸玉斗？"
        )
    )
    assert llm.recorded_histories[-1][0] == 5
    assert llm.recorded_histories[-1][1] == []


def test_extract_json_and_sanitize_llm_reply() -> None:
    parsed = _extract_json_object('前綴文字 {"reply": "依實作答", "n": 1} 結尾 {"extra": 2}')
    assert parsed == {"reply": "依實作答", "n": 1}

    assert _sanitize_llm_reply("第一人稱繁體中文古風白話回覆（150字內）：休得妄言無憑之事。」,\"") == "休得妄言無憑之事。」"
    assert _sanitize_llm_reply("清晰條理的繁體中文導師解答：這段说明范增已看穿刘邦。") == "這段說明范增已看穿劉邦。"
    assert _sanitize_llm_reply('詞語 "沛公" 不可錯讀。') == '詞語 "沛公" 不可錯讀。'


def test_openai_provider_prompts_and_json_cleanup() -> None:
    captured_calls: list[dict] = []

    class FakeMessage:
        def __init__(self, content: str) -> None:
            self.content = content

    class FakeChoice:
        def __init__(self, content: str) -> None:
            self.message = FakeMessage(content)

    class FakeResponse:
        def __init__(self, content: str) -> None:
            self.choices = [FakeChoice(content)]

    class FakeCompletions:
        def __init__(self, payloads: list[str]) -> None:
            self._payloads = list(payloads)

        async def create(self, **kwargs):
            captured_calls.append(kwargs)
            return FakeResponse(self._payloads.pop(0))

    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    theme = registry.get_theme("hongmenyan")
    act = theme.acts[0]
    character = next(c for c in theme.characters if c.id == "zhangliang")
    epistemic = registry.build_epistemic_context(theme, 1, "zhangliang", "劉邦為何急召項伯？")

    provider = OpenAIUeduProvider(base_url="http://127.0.0.1:11434/v1", api_key="ollama", model="qwen2.5:3b")
    provider.client.chat.completions = FakeCompletions(  # type: ignore[assignment]
        [
            "not valid json yet",
            json.dumps(
                {
                    "reply": '第一人稱繁體中文古風白話回覆（150字內）：此事关乎沛公军情。」,"',
                    "cited_segment_ids": None,
                    "quest_satisfied": "false",
                }
            ),
            json.dumps(
                {
                    "reply": '清晰條理的繁體中文導師解答：这里说明词性与语译。」,"',
                    "cited_segment_ids": "HMY-1-01",
                }
            ),
        ]
    )

    char_draft = asyncio.run(
        provider.generate_character_reply(theme, act, character, epistemic, "劉邦現在處境如何？", [])
    )
    assert "第一人稱繁體中文古風白話回覆" not in captured_calls[0]["messages"][0]["content"]
    # JSONDecodeError retry preserves Ollama json_object response_format
    assert captured_calls[1].get("response_format") == {"type": "json_object"}
    assert char_draft.reply == "此事關乎沛公軍情。」"
    assert char_draft.cited_segment_ids == []
    assert char_draft.quest_satisfied is False

    tutor_draft = asyncio.run(
        provider.generate_tutor_reply(theme, act, "這句怎麼翻譯？", [act.segments[0]])
    )
    assert "清晰條理的繁體中文導師解答" not in captured_calls[2]["messages"][0]["content"]
    assert tutor_draft.reply == "這裡說明詞性與語譯。」"
    assert tutor_draft.cited_segment_ids == ["HMY-1-01"]


def test_first_person_guidance_avoids_forcing_royal_title_on_all_characters() -> None:
    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    theme = registry.get_theme("hongmenyan")
    chars = {c.id: c for c in theme.characters}

    xiangyu_rule = _build_first_person_guidance(chars["xiangyu"])
    liubang_rule = _build_first_person_guidance(chars["liubang"])
    zhangliang_rule = _build_first_person_guidance(chars["zhangliang"])
    fanzeng_rule = _build_first_person_guidance(chars["fanzeng"])

    assert "本王、籍、吾" in xiangyu_rule
    assert "嚴禁誤稱「本王」" not in xiangyu_rule
    assert "臣、我、吾" in liubang_rule and "嚴禁誤稱「本王」" in liubang_rule
    assert "臣、良、在下" in zhangliang_rule and "嚴禁誤稱「本王」" in zhangliang_rule
    assert "老夫、臣、吾" in fanzeng_rule and "嚴禁誤稱「本王」" in fanzeng_rule

    legacy_zhangliang = chars["zhangliang"].model_copy(update={"first_person_pronouns": []})
    assert "嚴禁僭稱「本王」" in _build_first_person_guidance(legacy_zhangliang)


def test_guardrail_critic_fails_closed_and_retries_missing_is_safe() -> None:
    class FakeMessage:
        def __init__(self, content: str) -> None:
            self.content = content

    class FakeChoice:
        def __init__(self, content: str) -> None:
            self.message = FakeMessage(content)

    class FakeResponse:
        def __init__(self, content: str) -> None:
            self.choices = [FakeChoice(content)]

    class FakeCompletions:
        def __init__(self, payloads: list[str]) -> None:
            self._payloads = list(payloads)
            self.call_count = 0

        async def create(self, **kwargs):
            self.call_count += 1
            return FakeResponse(self._payloads.pop(0))

    registry = ThemeRegistry(PROJECT_ROOT / "themes")
    theme = registry.get_theme("hongmenyan")
    act = theme.acts[0]
    character = next(c for c in theme.characters if c.id == "xiangyu")
    epistemic = registry.build_epistemic_context(theme, 1, "xiangyu", "曹無傷告密")

    provider = OpenAIUeduProvider(base_url="http://127.0.0.1:11434/v1", api_key="ollama", model="qwen2.5:3b")

    # 1. String "false" must NOT become bool("false") == True, and must NOT trigger extra critic retry
    fake1 = FakeCompletions([json.dumps({"is_safe": "false", "reason": "提及乌江结局"})])
    provider.client.chat.completions = fake1  # type: ignore[assignment]
    v1 = asyncio.run(provider.check_spoiler_guardrail(theme, act, character, epistemic, "問結局", "草稿"))
    assert fake1.call_count == 1
    assert v1.is_safe is False
    assert "烏江" in v1.reason

    # 2. Missing is_safe retries critic once and accepts valid boolean on retry
    fake2 = FakeCompletions(
        [
            json.dumps({"reason": "漏了欄位"}),
            json.dumps({"is_safe": True, "reason": "談論曹無傷合規"}),
        ]
    )
    provider.client.chat.completions = fake2  # type: ignore[assignment]
    v2 = asyncio.run(provider.check_spoiler_guardrail(theme, act, character, epistemic, "曹無傷是誰？", "草稿"))
    assert fake2.call_count == 2
    assert v2.is_safe is True

    # 3. Missing is_safe twice fails closed with non-empty default reason
    fake3 = FakeCompletions([json.dumps({}), json.dumps({"is_safe": "unknown"})])
    provider.client.chat.completions = fake3  # type: ignore[assignment]
    v3 = asyncio.run(provider.check_spoiler_guardrail(theme, act, character, epistemic, "問問題", "草稿"))
    assert fake3.call_count == 2
    assert v3.is_safe is False
    assert "保守攔截" in v3.reason
