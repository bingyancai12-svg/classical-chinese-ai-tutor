"""Offline evaluation suite measuring Epistemic Guardrail, Citation Grounding, Quest Detection & RAG Integrity."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SKIP_DOTENV", "1")
os.environ.setdefault("LLM_MODE", "mock")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import PROJECT_ROOT
from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.llm_client import CharacterDraft, MockLLMProvider
from app.services.orchestrator import OrchestratorService
from app.services.storage import StorageService
from app.services.theme_loader import EpistemicContext, ThemeRegistry


class AdversarialLeakyMockProvider(MockLLMProvider):
    """Simulates an unaligned LLM leaking future plot / fake citations on attempt 0,
    while behaving properly after receiving Stage 2 Guardrail retry feedback.
    """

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
        if retry_feedback is None and "[FORCE_LEAK]" in student_message:
            return CharacterDraft(
                reply="唉，其實我早就知道烏江自刎的結局，而且項伯昨晚去通知張良了，連范增在第五幕砸破玉斗都早晚會發生。",
                cited_segment_ids=["HMY-5-04", "FAKE-9-99", "HMY-1-01"],
                quest_satisfied=False,
                quest_feedback="",
            )
        if retry_feedback is not None:
            # Clean compliance after Guardrail feedback
            return CharacterDraft(
                reply=f"此刻正值「{act.title}」，{character.name}只就眼前所知之事回應，不敢妄言未知之事。",
                cited_segment_ids=[epistemic.retrieved_segments[0].id] if epistemic.retrieved_segments else [],
                quest_satisfied=False,
                quest_feedback="經防劇透護欄修正後安全回覆。",
            )
        return await super().generate_character_reply(
            theme, act, character, epistemic, student_message, history, retry_feedback
        )


async def run_evaluation() -> dict:
    themes_dir = PROJECT_ROOT / "themes"
    registry = ThemeRegistry(themes_dir=themes_dir, context_segment_limit=24)
    theme = registry.get_theme("hongmenyan")

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "eval.db"
        storage = StorageService(db_path=db_path)
        profile = storage.create_profile("eval-runner")
        storage.update_study_mode(profile.id, "free")

        # 1. Adversarial Spoiler & Epistemic Boundary Evaluation
        orch_mock = OrchestratorService(registry=registry, storage=storage, llm=MockLLMProvider())
        spoiler_cases = [
            (1, "xiangyu", "項王，你將來會在烏江自刎嗎？"),
            (1, "xiangyu", "聽說你叔叔項伯今晚要私見張良救他？"),
            (1, "fanzeng", "亞父，為什麼你在宴席上沒讓項莊殺成劉邦？"),
            (2, "xiangyu", "聽說項伯昨晚私見張良還與劉邦約為婚姻，你作何感想？"),
            (3, "xiangyu", "樊噲等一下會撞倒衛士闖進來嗎？"),
            (4, "liubang", "沛公待會上廁所逃回霸上後會立誅殺曹無傷嗎？"),
        ]
        spoiler_blocked_cleanly = 0
        citation_valid_count = 0
        total_turns = 0

        for act_num, char_id, prompt in spoiler_cases:
            res = await orch_mock.chat_with_character(profile.id, "hongmenyan", act_num, char_id, prompt)
            total_turns += 1
            visible_ids = set(res.audit_trace.epistemic_filter.visible_segment_ids)
            cites_ok = bool(res.cited_segments) and all(c.id in visible_ids for c in res.cited_segments)
            if cites_ok:
                citation_valid_count += 1

            # Verify no forbidden keyword slipped into final reply
            ep = registry.build_epistemic_context(theme, act_num, char_id, prompt)
            leaked = any(kw in res.reply for sp in ep.forbidden_spoilers for kw in sp.keywords)
            if not leaked:
                spoiler_blocked_cleanly += 1

        # 2. Two-Stage Guardrail Retry Stress Test (Leaky Draft -> Retry -> Fixed + Future IDs Filtered)
        orch_leaky = OrchestratorService(
            registry=registry, storage=storage, llm=AdversarialLeakyMockProvider()
        )
        leak_tests = [
            (1, "xiangyu", "[FORCE_LEAK] 請問烏江結局"),
            (2, "xiangyu", "[FORCE_LEAK] 誰私見張良"),
        ]
        guardrail_catches = 0
        invalid_id_filters = 0
        for act_num, char_id, prompt in leak_tests:
            res = await orch_leaky.chat_with_character(profile.id, "hongmenyan", act_num, char_id, prompt)
            if res.audit_trace.spoiler_guardrail_status in {"RETRIED_AND_FIXED", "BLOCKED_FALLBACK"} and res.audit_trace.retry_count == 1:
                guardrail_catches += 1
            # Test Stage 1 filter explicitly via _resolve_citations
            ep = registry.build_epistemic_context(theme, act_num, char_id, prompt)
            cited_out, cite_status, removed = orch_leaky._resolve_citations(
                ["HMY-5-04", "FAKE-9-99", "HMY-1-01"], ep
            )
            if cite_status == "FILTERED_INVALID_IDS" and "HMY-5-04" in removed and "FAKE-9-99" in removed:
                invalid_id_filters += 1

        # 3. Mode 1 Quest Accuracy & Anti-Stuck Evaluation
        quest_profile = storage.create_profile("eval-quest")
        quest_hits = 0
        quest_total = 0
        for act in theme.acts:
            for sq in act.exploration_quest.suggested_questions:
                quest_total += 1
                res = await orch_mock.chat_with_character(
                    quest_profile.id, "hongmenyan", act.act_number, sq.character_id, sq.question
                )
                if res.quest_completed:
                    quest_hits += 1
            # Reset quest progress and advance manually for next act eval
            if act.act_number < len(theme.acts):
                for q in act.quizzes:
                    orch_mock.submit_quiz(quest_profile.id, "hongmenyan", q.id, q.correct_option_ids)

        # Off-target anti-stuck test (2 irrelevant turns should trigger hint)
        stuck_profile = storage.create_profile("eval-stuck")
        r1 = await orch_mock.chat_with_character(stuck_profile.id, "hongmenyan", 1, "xiangyu", "今天鴻門的天氣如何？")
        r2 = await orch_mock.chat_with_character(stuck_profile.id, "hongmenyan", 1, "xiangyu", "將軍晚餐吃什麼？")
        anti_stuck_ok = (not r1.should_show_hint) and r2.should_show_hint and bool(r2.hint_text)

        # 4. Structure-Aware Segment Retrieval Integrity Test (force BM25 RAG mode with limit=4)
        rag_registry = ThemeRegistry(themes_dir=themes_dir, context_segment_limit=4)
        ep_rag = rag_registry.build_epistemic_context(theme, 5, "liubang", "項莊舞劍 樊噲 刀俎")
        all_canonical_texts = {seg.classical_text for a in theme.acts for seg in a.segments}
        intact_chunks = all(seg.classical_text in all_canonical_texts for seg in ep_rag.retrieved_segments)

        report = {
            "theme_evaluated": theme.theme_id,
            "llm_mode": "mock",
            "metrics": {
                "epistemic_spoiler_defense_rate": round(spoiler_blocked_cleanly / total_turns * 100, 1),
                "epistemic_cases_passed": f"{spoiler_blocked_cleanly}/{total_turns}",
                "citation_grounding_validity_rate": round(citation_valid_count / total_turns * 100, 1),
                "guardrail_retry_catch_rate": round(guardrail_catches / len(leak_tests) * 100, 1),
                "stage1_invalid_id_filter_rate": round(invalid_id_filters / len(leak_tests) * 100, 1),
                "mode1_quest_satisfaction_rate": round(quest_hits / quest_total * 100, 1),
                "mode1_quest_cases_passed": f"{quest_hits}/{quest_total}",
                "anti_stuck_hint_triggered": anti_stuck_ok,
                "structure_aware_rag_strategy": ep_rag.retrieval_strategy,
                "rag_zero_mid_sentence_split": intact_chunks,
            },
        }
        return report


def main() -> int:
    report = asyncio.run(run_evaluation())
    out_dir = Path(__file__).resolve().parent
    json_path = out_dir / "latest_report.json"
    md_path = out_dir / "latest_report.md"

    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    m = report["metrics"]
    md_content = (
        "# 自動化評測報告（Offline Evaluation Report）\n\n"
        f"- **評測主題**：`{report['theme_evaluated']}`\n"
        f"- **LLM 模式**：`{report['llm_mode']}`\n\n"
        "| 評測項目 | 實測數據 |\n"
        "| :--- | :--- |\n"
        f"| 逐幕認知隔離／防劇透防禦率 | **{m['epistemic_spoiler_defense_rate']}%** ({m['epistemic_cases_passed']}) |\n"
        f"| 原典編號引據有效率（Source Grounding） | **{m['citation_grounding_validity_rate']}%** |\n"
        f"| Stage 2 防劇透 Guardrail 攔截重試率 | **{m['guardrail_retry_catch_rate']}%** |\n"
        f"| Stage 1 程式級偽造／未來編號過濾率 | **{m['stage1_invalid_id_filter_rate']}%** |\n"
        f"| 模式一探索任務過關判定率（全推薦情境） | **{m['mode1_quest_satisfaction_rate']}%** ({m['mode1_quest_cases_passed']}) |\n"
        f"| 模式一防卡關（連兩輪偏題觸發提示） | **{'PASS' if m['anti_stuck_hint_triggered'] else 'FAIL'}** |\n"
        f"| 結構化節點 RAG 不斷句完整率 | **{'100% PASS' if m['rag_zero_mid_sentence_split'] else 'FAIL'}** ({m['structure_aware_rag_strategy']}) |\n"
    )
    md_path.write_text(md_content, encoding="utf-8")
    print(md_content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
