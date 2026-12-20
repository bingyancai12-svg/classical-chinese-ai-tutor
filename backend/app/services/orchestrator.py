"""Multi-agent orchestration: Epistemic filtering, Two-stage Guardrail, Quest progression & GSAT Tutoring."""

from __future__ import annotations

from app.models.api import (
    CharacterChatResponse,
    CitedSegmentOut,
    DimensionMastery,
    EpistemicFilterTrace,
    GuardrailAuditTrace,
    ProgressStateOut,
    QuizSubmissionResponse,
    SummaryReportOut,
    TutorChatResponse,
)
from app.models.theme import GSATDimension, QuizQuestion, TextSegment, ThemePack
from app.services.llm_client import GuardrailVerdict, LLMProvider, normalize_zh
from app.services.storage import StorageService
from app.services.theme_loader import EpistemicContext, ThemeRegistry


ALL_GSAT_DIMENSIONS: list[GSATDimension] = [
    "字詞活用與一詞多義",
    "成語典故與修辭",
    "人物性格與敘事筆法",
    "情節因果與文意推論",
]


class OrchestratorService:
    """Coordinates Character Agent, Two-stage Guardrail, Tutor Agent, and GSAT progress."""

    def __init__(
        self,
        registry: ThemeRegistry,
        storage: StorageService,
        llm: LLMProvider,
    ) -> None:
        self.registry = registry
        self.storage = storage
        self.llm = llm

    def _find_character(self, theme: ThemePack, character_id: str):
        for ch in theme.characters:
            if ch.id == character_id:
                return ch
        raise KeyError(f"Character '{character_id}' not found in theme '{theme.theme_id}'")

    def _find_act(self, theme: ThemePack, act_number: int):
        for act in theme.acts:
            if act.act_number == act_number:
                return act
        raise KeyError(f"Act {act_number} not found in theme '{theme.theme_id}'")

    def _find_quiz(self, theme: ThemePack, quiz_id: str) -> tuple[int, QuizQuestion]:
        for act in theme.acts:
            for q in act.quizzes:
                if q.id == quiz_id:
                    return act.act_number, q
        for q in theme.final_quizzes:
            if q.id == quiz_id:
                return len(theme.acts), q
        raise KeyError(f"Quiz '{quiz_id}' not found in theme '{theme.theme_id}'")

    def _resolve_citations(
        self,
        raw_ids: list[str],
        epistemic: EpistemicContext,
    ) -> tuple[list[CitedSegmentOut], str, list[str]]:
        """Stage 1 deterministic programmatic check on cited_segment_ids."""
        visible_map: dict[str, TextSegment] = {s.id: s for s in epistemic.visible_segments}
        valid_ids: list[str] = []
        removed_ids: list[str] = []

        for cid in raw_ids:
            if cid in visible_map and cid not in valid_ids:
                valid_ids.append(cid)
            elif cid not in visible_map:
                removed_ids.append(cid)

        status: str = "PASS"
        if removed_ids:
            status = "FILTERED_INVALID_IDS"
        if not valid_ids and epistemic.retrieved_segments:
            fallback_seg = next(
                (s for s in epistemic.retrieved_segments if epistemic.segment_act_map.get(s.id) == epistemic.act_number),
                epistemic.retrieved_segments[0],
            )
            valid_ids.append(fallback_seg.id)
            if not removed_ids:
                status = "AUTO_ATTACHED"

        cited_out = [
            CitedSegmentOut(
                id=visible_map[cid].id,
                classical_text=visible_map[cid].classical_text,
                modern_translation=visible_map[cid].modern_translation,
                act_number=epistemic.segment_act_map[cid],
            )
            for cid in valid_ids
        ]
        return cited_out, status, removed_ids

    def _deterministic_spoiler_check(self, epistemic: EpistemicContext, draft_reply: str) -> tuple[bool, str]:
        """Fast deterministic check (with Simplified->Traditional normalization) before AI Guardrail."""
        normalized_reply = normalize_zh(draft_reply)
        for sp in epistemic.forbidden_spoilers:
            for kw in sp.keywords:
                if normalize_zh(kw) in normalized_reply:
                    return False, f"確定性規則偵測到禁忌詞「{kw}」（{sp.fact}）"
        return True, ""

    async def chat_with_character(
        self,
        profile_id: str,
        theme_id: str,
        act_number: int,
        character_id: str,
        message: str,
    ) -> CharacterChatResponse:
        theme = self.registry.get_theme(theme_id)
        act = self._find_act(theme, act_number)
        character = self._find_character(theme, character_id)
        progress = self.storage.get_or_init_progress(profile_id, theme_id)

        if progress.study_mode == "quest" and act_number > progress.highest_unlocked_act:
            raise ValueError(f"在任務引導模式下，第 {act_number} 幕尚未解鎖。")

        epistemic = self.registry.build_epistemic_context(
            theme=theme,
            act_number=act_number,
            character_id=character_id,
            query=message,
        )
        raw_history = self.storage.list_chat_messages(
            profile_id=profile_id,
            theme_id=theme_id,
            channel="character",
            character_id=character_id,
        )
        # Isolate conversation turns strictly to the current act so prior-act replies do not trigger repetition
        history = [m for m in raw_history if int(m.get("act_number", 1)) == act_number]

        # Generate initial draft
        draft = await self.llm.generate_character_reply(
            theme=theme,
            act=act,
            character=character,
            epistemic=epistemic,
            student_message=message,
            history=history,
        )

        # Stage 2 Guardrail: deterministic keyword check + AI spoiler critic (retry at most once)
        retry_count = 0
        guardrail_status = "PASS"
        guardrail_reason = ""

        det_ok, det_reason = self._deterministic_spoiler_check(epistemic, draft.reply)
        if det_ok:
            try:
                verdict = await self.llm.check_spoiler_guardrail(
                    theme=theme,
                    act=act,
                    character=character,
                    epistemic=epistemic,
                    student_message=message,
                    draft_reply=draft.reply,
                )
            except Exception as e:
                print(
                    f"[Orchestrator][guardrail_fallback] reason={type(e).__name__}: {str(e)[:120]}",
                    flush=True,
                )
                verdict = GuardrailVerdict(is_safe=det_ok, reason=det_reason or "護欄呼叫例外，降級採用確定性檢查結果")
            is_safe = verdict.is_safe
            guardrail_reason = verdict.reason
        else:
            is_safe = False
            guardrail_reason = det_reason

        if not is_safe:
            retry_count = 1
            retry_draft = await self.llm.generate_character_reply(
                theme=theme,
                act=act,
                character=character,
                epistemic=epistemic,
                student_message=message,
                history=history,
                retry_feedback=guardrail_reason,
            )
            det_ok2, det_reason2 = self._deterministic_spoiler_check(epistemic, retry_draft.reply)
            if det_ok2:
                try:
                    verdict2 = await self.llm.check_spoiler_guardrail(
                        theme=theme,
                        act=act,
                        character=character,
                        epistemic=epistemic,
                        student_message=message,
                        draft_reply=retry_draft.reply,
                    )
                except Exception as e:
                    print(
                        f"[Orchestrator][guardrail_fallback] reason={type(e).__name__}: {str(e)[:120]}",
                        flush=True,
                    )
                    verdict2 = GuardrailVerdict(
                        is_safe=det_ok2, reason=det_reason2 or "護欄呼叫例外，降級採用確定性檢查結果"
                    )
                safe_after_retry = verdict2.is_safe
                if safe_after_retry:
                    draft = retry_draft
                    guardrail_status = "RETRIED_AND_FIXED"
                else:
                    guardrail_reason = verdict2.reason
            else:
                safe_after_retry = False
                guardrail_reason = det_reason2

            if not safe_after_retry:
                guardrail_status = "BLOCKED_FALLBACK"
                draft.reply = (
                    f"（Guardrail 安全護欄介入）此刻尚處第 {act.act_number} 幕時序，"
                    f"{character.name}僅能就當前自身所知與可見事蹟作答，無法談及未知或後續之事。"
                )
                draft.quest_satisfied = False

        # Stage 1 Citation Validation
        cited_segments, cite_status, removed_ids = self._resolve_citations(
            draft.cited_segment_ids, epistemic
        )

        # Quest & anti-stuck turn tracking
        already_done = act_number in progress.completed_quest_acts
        off_turns = progress.off_target_turns_by_act.get(act_number, 0)
        quest_completed = already_done or draft.quest_satisfied

        if draft.quest_satisfied and not already_done:
            progress.completed_quest_acts.append(act_number)
            if progress.study_mode == "quest" and act_number < len(theme.acts):
                progress.highest_unlocked_act = max(progress.highest_unlocked_act, act_number + 1)
        elif not quest_completed:
            off_turns += 1
            progress.off_target_turns_by_act[act_number] = off_turns

        should_show_hint = (not quest_completed) and (off_turns >= 2)
        hint_text = act.exploration_quest.hint if should_show_hint else None

        self.storage.save_progress(progress)

        audit_trace = GuardrailAuditTrace(
            llm_mode=self.llm.mode_name,
            programmatic_citation_check=cite_status,  # type: ignore[arg-type]
            invalid_cited_ids_removed=removed_ids,
            spoiler_guardrail_status=guardrail_status,  # type: ignore[arg-type]
            retry_count=retry_count,
            guardrail_reason=guardrail_reason or "通過防劇透與原典認知邊界審查。",
            epistemic_filter=EpistemicFilterTrace(
                act_number=act_number,
                character_id=character_id,
                visible_segment_ids=[s.id for s in epistemic.visible_segments],
                retrieved_segment_ids=[s.id for s in epistemic.retrieved_segments],
                retrieval_strategy=epistemic.retrieval_strategy,
                visible_relation_count=len(epistemic.visible_relations),
                blocked_spoiler_facts=[sp.fact for sp in epistemic.forbidden_spoilers],
            ),
        )

        # Persist conversation turns
        self.storage.append_chat_message(
            profile_id=profile_id,
            theme_id=theme_id,
            act_number=act_number,
            channel="character",
            character_id=character_id,
            role="user",
            content=message,
        )
        self.storage.append_chat_message(
            profile_id=profile_id,
            theme_id=theme_id,
            act_number=act_number,
            channel="character",
            character_id=character_id,
            role="assistant",
            content=draft.reply,
            metadata={
                "cited_segments": [c.model_dump() for c in cited_segments],
                "audit_trace": audit_trace.model_dump(),
            },
        )

        return CharacterChatResponse(
            character_id=character.id,
            character_name=character.name,
            reply=draft.reply,
            cited_segments=cited_segments,
            quest_completed=quest_completed,
            off_target_turns=off_turns,
            should_show_hint=should_show_hint,
            hint_text=hint_text,
            audit_trace=audit_trace,
        )

    async def chat_with_tutor(
        self,
        profile_id: str,
        theme_id: str,
        act_number: int,
        question: str,
        quiz_id: str | None = None,
    ) -> TutorChatResponse:
        theme = self.registry.get_theme(theme_id)
        act = self._find_act(theme, act_number)
        epistemic = self.registry.build_tutor_context(
            theme=theme,
            act_number=act_number,
            query=question,
        )
        raw_history = self.storage.list_chat_messages(
            profile_id=profile_id,
            theme_id=theme_id,
            channel="tutor",
            character_id="tutor",
        )
        # Isolate tutor conversation turns strictly to the current act (same rule as character chat)
        history = [m for m in raw_history if int(m.get("act_number", 1)) == act_number]

        quiz_context: str | None = None
        if quiz_id:
            _, quiz = self._find_quiz(theme, quiz_id)
            quiz_context = f"題目：{quiz.prompt}｜考點維度：{quiz.dimension}｜標準詳解：{quiz.explanation}"

        progress = self.storage.get_or_init_progress(profile_id, theme_id)
        faq_context: str | None = None
        if theme.final_quizzes and progress.highest_unlocked_act >= len(theme.acts):
            faq_lines = [
                f"- [{q.id}] 題目：{q.prompt}\n  正解：{','.join(q.correct_option_ids)}\n  解析：{q.explanation}"
                for q in theme.final_quizzes
            ]
            faq_context = "\n".join(faq_lines)

        draft = await self.llm.generate_tutor_reply(
            theme=theme,
            act=act,
            epistemic=epistemic,
            question=question,
            quiz_context=quiz_context,
            history=history,
            faq_context=faq_context,
        )
        cited_segments, cite_status, _ = self._resolve_citations(
            draft.cited_segment_ids, epistemic
        )

        self.storage.append_chat_message(
            profile_id=profile_id,
            theme_id=theme_id,
            act_number=act_number,
            channel="tutor",
            character_id="tutor",
            role="user",
            content=question,
        )
        self.storage.append_chat_message(
            profile_id=profile_id,
            theme_id=theme_id,
            act_number=act_number,
            channel="tutor",
            character_id="tutor",
            role="assistant",
            content=draft.reply,
            metadata={"cited_segments": [c.model_dump() for c in cited_segments]},
        )

        return TutorChatResponse(
            reply=draft.reply,
            cited_segments=cited_segments,
            audit_note=f"mode={self.llm.mode_name}, citation_check={cite_status}",
        )

    def submit_quiz(
        self,
        profile_id: str,
        theme_id: str,
        quiz_id: str,
        selected_option_ids: list[str],
    ) -> QuizSubmissionResponse:
        theme = self.registry.get_theme(theme_id)
        act_number, quiz = self._find_quiz(theme, quiz_id)
        progress = self.storage.get_or_init_progress(profile_id, theme_id)

        is_correct = sorted(set(selected_option_ids)) == sorted(set(quiz.correct_option_ids))
        attempts = progress.quiz_attempts.get(quiz.id, 0) + 1
        progress.quiz_attempts[quiz.id] = attempts
        progress.quiz_results[quiz.id] = is_correct
        answer_revealed = is_correct or attempts >= 2

        # Track per-act quiz completion if the act defines quizzes; inter-act unlocking
        # in Quest Mode is driven solely by completed_quest_acts.
        if act_number > 0:
            act = self._find_act(theme, act_number)
            if act.quizzes and all(progress.quiz_results.get(q.id) is True for q in act.quizzes):
                if act_number not in progress.passed_quiz_acts:
                    progress.passed_quiz_acts.append(act_number)

        self.storage.save_progress(progress)

        # Resolve related original segments
        seg_lookup: dict[str, tuple[int, TextSegment]] = {}
        for a in theme.acts:
            for seg in a.segments:
                seg_lookup[seg.id] = (a.act_number, seg)

        related = [
            CitedSegmentOut(
                id=seg_lookup[sid][1].id,
                classical_text=seg_lookup[sid][1].classical_text,
                modern_translation=seg_lookup[sid][1].modern_translation,
                act_number=seg_lookup[sid][0],
            )
            for sid in quiz.related_segment_ids
            if sid in seg_lookup
        ]

        return QuizSubmissionResponse(
            quiz_id=quiz.id,
            is_correct=is_correct,
            attempts=attempts,
            answer_revealed=answer_revealed,
            correct_option_ids=quiz.correct_option_ids if answer_revealed else None,
            explanation=quiz.explanation if answer_revealed else None,
            dimension=quiz.dimension,
            related_segments=related,
        )

    def advance_act(self, profile_id: str, theme_id: str, target_act: int) -> ProgressStateOut:
        theme = self.registry.get_theme(theme_id)
        if target_act < 1 or target_act > len(theme.acts):
            raise ValueError(f"Invalid target_act {target_act}")

        progress = self.storage.get_or_init_progress(profile_id, theme_id)
        if progress.study_mode == "quest" and target_act > progress.highest_unlocked_act:
            raise ValueError(
                f"第 {target_act} 幕尚未解鎖，請先完成第 {progress.current_act} 幕之探索任務。"
            )
        progress.current_act = target_act
        if progress.study_mode == "free":
            progress.highest_unlocked_act = max(progress.highest_unlocked_act, target_act)
        self.storage.save_progress(progress)
        return progress

    def build_summary_report(self, profile_id: str, theme_id: str) -> SummaryReportOut:
        theme = self.registry.get_theme(theme_id)
        progress = self.storage.get_or_init_progress(profile_id, theme_id)

        all_quizzes: list[tuple[int, QuizQuestion]] = []
        for a in theme.acts:
            for q in a.quizzes:
                all_quizzes.append((a.act_number, q))
        for q in theme.final_quizzes:
            all_quizzes.append((len(theme.acts), q))

        dim_stats: dict[GSATDimension, list[int]] = {d: [0, 0] for d in ALL_GSAT_DIMENSIONS}
        weak_acts: set[int] = set()
        attempted = 0
        correct = 0

        for act_num, quiz in all_quizzes:
            if quiz.id in progress.quiz_results:
                attempted += 1
                dim_stats[quiz.dimension][0] += 1
                if progress.quiz_results[quiz.id]:
                    correct += 1
                    dim_stats[quiz.dimension][1] += 1
                else:
                    weak_acts.add(act_num)

        dimensions_out: list[DimensionMastery] = []
        weak_dims: list[str] = []
        untested_dims: list[str] = []
        for dim in ALL_GSAT_DIMENSIONS:
            att, cor = dim_stats[dim]
            acc = round((cor / att) * 100, 1) if att > 0 else 0.0
            if att == 0:
                status = "尚未測驗"
                untested_dims.append(dim)
            elif acc >= 80.0:
                status = "精熟"
            elif acc >= 50.0:
                status = "尚可"
            else:
                status = "待加強"
                weak_dims.append(dim)
            dimensions_out.append(
                DimensionMastery(
                    dimension=dim,
                    attempted=att,
                    correct=cor,
                    accuracy=acc,
                    status=status,  # type: ignore[arg-type]
                )
            )

        overall_acc = round((correct / attempted) * 100, 1) if attempted > 0 else 0.0
        completed_acts = (
            len(progress.passed_quiz_acts)
            if progress.study_mode == "quest"
            else progress.highest_unlocked_act
        )

        if attempted == 0:
            tutor_summary = f"尚未作答《{theme.title}》學測檢核題，建議完成各幕任務或總測驗後查看個人化弱項診斷！"
        elif weak_dims:
            acts_str = "、".join(f"第 {a} 幕" for a in sorted(weak_acts)) or "相關段落"
            extra = (
                f"；另有【{'、'.join(untested_dims)}】尚未測驗。"
                if untested_dims
                else "。"
            )
            tutor_summary = (
                f"你在《{theme.title}》已完成 {attempted} 題（整體正確率 {overall_acc}%）。"
                f"建議優先加強【{'、'.join(weak_dims)}】，可回頭重讀 {acts_str} 的高頻字詞解析或向導師提問釐清{extra}"
            )
        elif untested_dims:
            tutor_summary = (
                f"目前表現穩健！你在《{theme.title}》已作答 {attempted} 題（正確率 {overall_acc}%），"
                f"尚有【{'、'.join(untested_dims)}】尚未測驗，完成後續幕次或總測驗即可獲得完整四維度診斷。"
            )
        else:
            tutor_summary = (
                f"表現極佳！你在《{theme.title}》完成 {attempted} 題且正確率達 {overall_acc}%，"
                f"已全面涵蓋並紮實掌握四大高中學測國文維度。"
            )

        return SummaryReportOut(
            profile_id=profile_id,
            theme_id=theme_id,
            study_mode=progress.study_mode,
            total_acts=len(theme.acts),
            completed_acts=completed_acts,
            total_quizzes=len(all_quizzes),
            attempted_quizzes=attempted,
            correct_quizzes=correct,
            overall_accuracy=overall_acc,
            dimensions=dimensions_out,
            recommended_review_acts=sorted(weak_acts),
            tutor_summary=tutor_summary,
        )
