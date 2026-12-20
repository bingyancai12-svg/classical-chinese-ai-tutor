"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Award,
  BarChart3,
  BookMarked,
  Check,
  CheckCircle2,
  GraduationCap,
  Lock,
  Send,
  Sparkles,
  XCircle,
} from "lucide-react";
import type {
  Act,
  CitedSegment,
  QuizQuestion,
  QuizSubmissionResponse,
  StudyMode,
  SummaryReport,
} from "@/types/literary";

export interface LocalTutorMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citedSegments?: CitedSegment[];
}

interface QuizPanelProps {
  act: Act;
  allActs: Act[];
  finalQuizzes: QuizQuestion[];
  studyMode: StudyMode;
  quizUnlocked: boolean;
  quizPassedForCurrentAct: boolean;
  quizResults: Record<string, boolean>;
  quizAttempts: Record<string, number>;
  submissions: Record<string, QuizSubmissionResponse>;
  onSubmitQuiz: (
    quizId: string,
    selectedIds: string[]
  ) => Promise<QuizSubmissionResponse>;
  onCiteClick: (segmentId: string, actNumber: number) => void;
  onAskTutorAboutQuiz: (quiz: QuizQuestion) => void;
  onAdvanceAct: (targetAct: number) => void;
  onJumpToReport: () => void;
}

export function QuizPanel({
  act,
  allActs,
  finalQuizzes,
  studyMode,
  quizUnlocked,
  quizPassedForCurrentAct,
  quizResults,
  quizAttempts,
  submissions,
  onSubmitQuiz,
  onCiteClick,
  onAskTutorAboutQuiz,
  onAdvanceAct,
  onJumpToReport,
}: QuizPanelProps) {
  const [draftSelections, setDraftSelections] = useState<
    Record<string, string[]>
  >({});
  const [submittingId, setSubmittingId] = useState<string | null>(null);

  const finalActNumber = allActs[allActs.length - 1]?.act_number ?? allActs.length;

  const isLocked = !quizUnlocked;

  const displayedQuizzes: Array<{ groupLabel: string; quiz: QuizQuestion }> =
    studyMode === "quest"
      ? [
          ...act.quizzes.map((q) => ({
            groupLabel: `第 ${act.act_number} 幕`,
            quiz: q,
          })),
          ...finalQuizzes.map((q) => ({
            groupLabel: "全篇學測統整",
            quiz: q,
          })),
        ]
      : [
          ...allActs.flatMap((a) =>
            a.quizzes.map((q) => ({
              groupLabel: `第 ${a.act_number} 幕`,
              quiz: q,
            }))
          ),
          ...finalQuizzes.map((q) => ({
            groupLabel: "全篇學測統整",
            quiz: q,
          })),
        ];

  const solvedCount = displayedQuizzes.filter(
    ({ quiz }) => quizResults[quiz.id] === true
  ).length;

  const actNumberBySegmentId = new Map<string, number>();
  allActs.forEach((a) =>
    a.segments.forEach((seg) => actNumberBySegmentId.set(seg.id, a.act_number))
  );

  const toggleOption = (quiz: QuizQuestion, optId: string) => {
    setDraftSelections((prev) => {
      const curr = prev[quiz.id] ?? [];
      if (quiz.question_type === "single") {
        return { ...prev, [quiz.id]: [optId] };
      }
      const exists = curr.includes(optId);
      return {
        ...prev,
        [quiz.id]: exists
          ? curr.filter((x) => x !== optId)
          : [...curr, optId],
      };
    });
  };

  const handleGrade = async (quiz: QuizQuestion) => {
    const picked = draftSelections[quiz.id] ?? [];
    if (!picked.length || submittingId) return;
    setSubmittingId(quiz.id);
    try {
      await onSubmitQuiz(quiz.id, picked);
    } finally {
      setSubmittingId(null);
    }
  };

  if (isLocked) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-amber-300 bg-amber-50/75 p-8 text-center">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-amber-100 text-amber-800">
          <Lock className="h-6 w-6" />
        </div>
        <h3 className="text-sm font-bold text-[#1f1b16]">
          {studyMode === "quest" ? "先問完角色再來測驗！" : "學測檢核尚未開啟"}
        </h3>
        <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-[#5c5346]">
          {studyMode === "quest"
            ? `目前處於「闖關學習模式」，請先完成第 ${finalActNumber} 幕的探索任務，學測檢核才會開放。`
            : `請先前往第 ${finalActNumber} 幕點亮學測檢核，之後跳到任何一幕都會保持開啟。`}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4 overflow-y-auto max-h-[600px] pr-1">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e7dcc7] bg-[#fbf7ee] px-4 py-2.5 text-xs text-[#4f4537]">
        <span>📖 學測檢核卷（涵蓋學測四大素養維度）</span>
        <span className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-[#6b4c24] border border-[#e2d6bf]">
          已完成 {solvedCount} / {displayedQuizzes.length} 題
        </span>
      </div>

      {studyMode === "quest" && quizPassedForCurrentAct && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-400 bg-teal-50 px-4 py-3 text-xs text-teal-950 shadow-xs">
          <span className="font-bold">
            🎉 太棒了！第 {act.act_number} 幕探索任務與檢核全數過關！
          </span>
          {act.act_number < allActs.length ? (
            <button
              type="button"
              onClick={() => onAdvanceAct(act.act_number + 1)}
              className="rounded-lg bg-teal-700 px-3.5 py-1.5 font-semibold text-white hover:bg-teal-800 transition"
            >
              前往第 {act.act_number + 1} 幕 →
            </button>
          ) : (
            <button
              type="button"
              onClick={onJumpToReport}
              className="rounded-lg bg-teal-700 px-3.5 py-1.5 font-semibold text-white hover:bg-teal-800 transition"
            >
              查看完整學習診斷 →
            </button>
          )}
        </div>
      )}

      {displayedQuizzes.map(({ groupLabel, quiz }, qIdx) => {
        const picked = draftSelections[quiz.id] ?? [];
        const submission = submissions[quiz.id];
        const recorded = quizResults[quiz.id];
        const showPersistedResult = !submission && recorded !== undefined;
        const isMultiple = quiz.question_type === "multiple";
        const revealed = submission
          ? submission.answer_revealed
          : recorded === true ||
            (recorded === false && (quizAttempts[quiz.id] ?? 0) >= 2);
        const effectiveCorrectIds = submission
          ? submission.correct_option_ids
          : revealed
            ? quiz.correct_option_ids
            : null;
        const panelTitle = submission
          ? submission.is_correct
            ? "✅ 回答正確！"
            : submission.answer_revealed
              ? `❌ 正確答案為 ${(
                  submission.correct_option_ids ?? []
                ).join("、")}（可直接修改選項再送出訂正）`
              : "❌ 尚未答對，可修改選項再送出訂正"
          : recorded === true
            ? "✅ 回答正確！"
            : revealed
              ? `❌ 正確答案為 ${quiz.correct_option_ids.join(
                  "、"
                )}（可直接修改選項再送出訂正）`
              : "❌ 尚未答對，可修改選項再送出訂正";
        const panelExplanation = submission
          ? submission.answer_revealed
            ? submission.explanation
            : null
          : recorded === false && revealed
            ? quiz.explanation
            : null;
        const relatedSegments: Array<{ id: string; act_number: number }> =
          submission
            ? submission.related_segments
            : showPersistedResult
              ? quiz.related_segment_ids
                  .map((id) => {
                    const actNumber = actNumberBySegmentId.get(id);
                    return actNumber === undefined
                      ? null
                      : { id, act_number: actNumber };
                  })
                  .filter(
                    (s): s is { id: string; act_number: number } => s !== null
                  )
              : [];

        return (
          <div
            key={quiz.id}
            className="rounded-xl border border-[#dfd2b9] bg-white p-4 shadow-xs"
          >
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded bg-[#f0e7d6] px-2 py-0.5 font-bold text-[#6b4c24]">
                  Q{qIdx + 1} · {groupLabel}
                </span>
                <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 font-semibold text-indigo-900">
                  {quiz.dimension}
                </span>
                <span className="rounded-full bg-stone-100 px-2 py-0.5 font-medium text-stone-700">
                  {isMultiple ? "多選題（複選）" : "單選題"}
                </span>
              </div>

              {recorded !== undefined && (
                <span
                  className={`inline-flex items-center gap-1 font-bold ${
                    recorded ? "text-teal-700" : "text-rose-700"
                  }`}
                >
                  {recorded ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" /> 答對
                    </>
                  ) : (
                    <>
                      <XCircle className="h-3.5 w-3.5" /> 待訂正
                    </>
                  )}
                </span>
              )}
            </div>

            <p className="text-[13.5px] font-semibold leading-relaxed text-[#1f1b16]">
              {quiz.prompt}
            </p>

            <div className="mt-3 space-y-2">
              {quiz.options.map((opt) => {
                const isSelected = picked.includes(opt.id);
                const isAnswer =
                  effectiveCorrectIds?.includes(opt.id) ?? false;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => toggleOption(quiz, opt.id)}
                    className={`flex w-full items-start gap-2.5 rounded-xl border px-3 py-2.5 text-left text-xs transition ${
                      revealed && isAnswer
                        ? "border-teal-500 bg-teal-50/75 text-teal-950"
                        : isSelected
                        ? "border-[#991b1b] bg-red-50/60 text-[#1f1b16] ring-1 ring-[#991b1b]/30"
                        : "border-[#e7dcc7] bg-[#fffdf9] hover:border-[#c8b698] hover:bg-[#fbf7ee]"
                    }`}
                  >
                    <span
                      className={`mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center border text-[11px] font-bold ${
                        isMultiple ? "rounded-md" : "rounded-full"
                      } ${
                        isSelected
                          ? "border-[#991b1b] bg-[#991b1b] text-white"
                          : "border-[#c8b698] bg-white text-[#5c5346]"
                      }`}
                    >
                      {isMultiple && isSelected ? (
                        <Check className="h-3 w-3" />
                      ) : (
                        opt.id
                      )}
                    </span>
                    <span className="leading-relaxed">
                      {isMultiple && (
                        <strong className="mr-1">{opt.id}.</strong>
                      )}
                      {opt.text}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <button
                type="button"
                disabled={!picked.length || submittingId === quiz.id}
                onClick={() => handleGrade(quiz)}
                className="rounded-lg bg-[#991b1b] px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-[#7f1d1d] disabled:cursor-not-allowed disabled:opacity-45"
              >
                {submittingId === quiz.id ? "批改中..." : "送出對答案"}
              </button>

              {revealed && (
                <button
                  type="button"
                  onClick={() => onAskTutorAboutQuiz(quiz)}
                  className="inline-flex items-center gap-1 rounded-lg border border-teal-300 bg-teal-50 px-3 py-1.5 text-xs font-semibold text-teal-900 hover:bg-teal-100 transition"
                >
                  <GraduationCap className="h-3.5 w-3.5" />
                  問導師這題
                </button>
              )}
            </div>

            {(submission || showPersistedResult) && (
              <div
                className={`mt-3 rounded-xl border p-3 text-xs leading-relaxed ${
                  (submission ? submission.is_correct : recorded)
                    ? "border-teal-300 bg-teal-50/75 text-teal-950"
                    : "border-rose-300 bg-rose-50/75 text-rose-950"
                }`}
              >
                <div className="font-bold">{panelTitle}</div>
                {panelExplanation && <p className="mt-1">{panelExplanation}</p>}
                {relatedSegments.length > 0 && (
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold">對照原典：</span>
                    {relatedSegments.map((seg) => (
                      <button
                        key={seg.id}
                        type="button"
                        onClick={() => onCiteClick(seg.id, seg.act_number)}
                        className="rounded bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-teal-800 border border-teal-300 hover:bg-teal-100"
                      >
                        📜 {seg.id}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

function renderRichBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, idx) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={idx} className="font-bold text-teal-950">
            {part.slice(2, -2)}
          </strong>
        ) : (
          <React.Fragment key={idx}>{part}</React.Fragment>
        )
      )}
    </>
  );
}

interface TutorAndSummaryPanelProps {
  act: Act;
  summary: SummaryReport | null;
  tutorMessages: LocalTutorMessage[];
  focusedQuiz: QuizQuestion | null;
  sending: boolean;
  onSendTutor: (question: string, quizId?: string) => Promise<void>;
  onCiteClick: (segmentId: string, actNumber: number) => void;
  onJumpToAct: (actNumber: number) => void;
}

const TUTOR_STARTERS = [
  "幫我整理本幕最容易考錯的一詞多義",
  "為什麼這幕的轉折這麼關鍵？",
  "比較這幕登場人物的性格差異",
];

export function TutorAndSummaryPanel({
  act,
  summary,
  tutorMessages,
  focusedQuiz,
  sending,
  onSendTutor,
  onCiteClick,
  onJumpToAct,
}: TutorAndSummaryPanelProps) {
  const [question, setQuestion] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [tutorMessages, sending]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || sending) return;
    setQuestion("");
    await onSendTutor(trimmed, focusedQuiz?.id);
  };

  return (
    <div className="flex flex-col gap-3">
      {/* 4-Dimension GSAT Mastery Card */}
      {summary && (
        <div className="rounded-xl border border-[#dfd2b9] bg-[#fbf7ee] p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-[#1f1b16]">
              <BarChart3 className="h-4 w-4 text-[#991b1b]" />
              學測四大維度掌握度
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-[#4f4537] border border-[#e2d6bf]">
                {summary.attempted_quizzes} / {summary.total_quizzes} 題
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-teal-700 px-2.5 py-0.5 font-semibold text-white">
                <Award className="h-3 w-3" />
                {summary.overall_accuracy}%
              </span>
            </div>
          </div>

          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {summary.dimensions.map((d) => (
              <div
                key={d.dimension}
                className="rounded-lg border border-[#e7dcc7] bg-white p-2.5 text-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#1f1b16]">
                    {d.dimension}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      d.status === "精熟"
                        ? "bg-teal-100 text-teal-900"
                        : d.status === "尚可"
                        ? "bg-amber-100 text-amber-900"
                        : d.status === "待加強"
                        ? "bg-rose-100 text-rose-900"
                        : "bg-stone-100 text-stone-600"
                    }`}
                  >
                    {d.status}
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#efe7d8]">
                  <div
                    className="h-full rounded-full bg-[#991b1b] transition-all"
                    style={{ width: `${d.accuracy}%` }}
                  />
                </div>
                <div className="mt-1 text-[10px] text-[#6d5f4c]">
                  {d.correct} / {d.attempted} 題正確（{d.accuracy}%）
                </div>
              </div>
            ))}
          </div>

          <p className="mt-2.5 rounded-lg bg-white/95 px-3 py-2 text-xs leading-relaxed text-[#463c2d] border border-[#eae0ce]">
            {summary.tutor_summary}
          </p>

          {summary.recommended_review_acts.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="font-semibold text-rose-800">建議複習：</span>
              {summary.recommended_review_acts.map((aNum) => (
                <button
                  key={aNum}
                  type="button"
                  onClick={() => onJumpToAct(aNum)}
                  className="rounded bg-rose-100 px-2 py-0.5 font-semibold text-rose-900 hover:bg-rose-200"
                >
                  回第 {aNum} 幕
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tutor Chat */}
      <div className="rounded-xl border border-[#dfd2b9] bg-white p-3.5">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold text-teal-900">
            <BookMarked className="h-4 w-4" />
            🎓 AI 國文導師（第 {act.act_number} 幕即時伴學）
          </span>
          {focusedQuiz && (
            <span className="rounded bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-800 border border-teal-200">
              對焦考題
            </span>
          )}
        </div>

        {/* One-Click Smart Tutor Starters */}
        <div className="mb-2.5 flex flex-wrap gap-1.5">
          {TUTOR_STARTERS.map((q) => (
            <button
              key={q}
              type="button"
              disabled={sending}
              onClick={() => onSendTutor(q, focusedQuiz?.id)}
              className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50/70 px-2.5 py-1 text-[11px] font-medium text-teal-900 transition hover:border-teal-400 hover:bg-teal-100 disabled:opacity-50"
            >
              <Sparkles className="h-3 w-3 text-teal-700" />
              {q}
            </button>
          ))}
        </div>

        <div className="space-y-2.5 overflow-y-auto min-h-[175px] max-h-[245px] pr-1">
          {tutorMessages.length === 0 && !sending ? (
            <div className="py-6 text-center text-xs text-[#7c6e59]">
              點上方快捷主題，或輸入任何詞義、文法倒裝、人物筆法問題向導師發問！
            </div>
          ) : (
            tutorMessages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${
                  m.role === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                    m.role === "user"
                      ? "bg-teal-800 text-white"
                      : "border border-teal-200 bg-teal-50/55 text-[#1f1b16]"
                  }`}
                >
                  <p className="whitespace-pre-wrap">
                    {renderRichBold(m.content)}
                  </p>
                  {m.role === "assistant" &&
                    m.citedSegments &&
                    m.citedSegments.length > 0 && (
                      <div className="mt-1.5 flex flex-wrap gap-1 border-t border-teal-200 pt-1.5">
                        {m.citedSegments.map((c) => (
                          <button
                            key={c.id}
                            type="button"
                            onClick={() => onCiteClick(c.id, c.act_number)}
                            className="rounded bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-teal-800 border border-teal-300 hover:bg-teal-100"
                          >
                            📜 {c.id} 跳至原文
                          </button>
                        ))}
                      </div>
                    )}
                </div>
              </div>
            ))
          )}

          {sending && (
            <div className="inline-flex items-center gap-2 rounded-2xl border border-teal-200 bg-teal-50/60 px-3.5 py-2 text-xs text-teal-900">
              <span className="flex gap-1">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-teal-700 [animation-delay:0ms]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-teal-700 [animation-delay:150ms]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-teal-700 [animation-delay:300ms]" />
              </span>
              國文導師整理解析中…
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form onSubmit={handleSubmit} className="mt-2.5 flex gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={sending}
            placeholder="輸入古文字詞、成語典故或測驗疑點..."
            className="flex-1 rounded-xl border border-[#d6c7aa] bg-[#fffdf9] px-3 py-2 text-xs text-[#1f1b16] focus:border-teal-700 focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !question.trim()}
            className="inline-flex items-center gap-1 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            提問
          </button>
        </form>
      </div>
    </div>
  );
}
