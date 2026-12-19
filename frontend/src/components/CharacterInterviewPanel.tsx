"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
  MessageCircle,
  ScrollText,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type {
  Act,
  CharacterProfile,
  CitedSegment,
  GuardrailAuditTrace,
  StoredChatMessage,
  StudyMode,
} from "@/types/literary";

export interface LocalChatItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  citedSegments?: CitedSegment[];
  auditTrace?: GuardrailAuditTrace;
}

interface CharacterInterviewPanelProps {
  act: Act;
  allCharacters: CharacterProfile[];
  studyMode: StudyMode;
  selectedCharacterId: string;
  onSelectCharacter: (charId: string) => void;
  messages: LocalChatItem[];
  questCompleted: boolean;
  offTargetTurns: number;
  inspectorEnabled: boolean;
  sending: boolean;
  sendingCharacterId: string | null;
  onSendMessage: (message: string, characterId?: string) => Promise<void>;
  onCiteClick: (segmentId: string, actNumber: number) => void;
  onJumpToQuiz: () => void;
}

export function mapStoredMessagesToChatItems(
  rows: StoredChatMessage[]
): LocalChatItem[] {
  return rows.map((r) => ({
    id: `stored-${r.id}`,
    role: r.role,
    content: r.content,
    citedSegments: r.metadata?.cited_segments,
    auditTrace: r.metadata?.audit_trace,
  }));
}

function renderFormattedText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return (
    <>
      {parts.map((part, idx) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong key={idx} className="font-bold text-[#1f1b16]">
            {part.slice(2, -2)}
          </strong>
        ) : (
          <React.Fragment key={idx}>{part}</React.Fragment>
        )
      )}
    </>
  );
}

export default function CharacterInterviewPanel({
  act,
  allCharacters,
  studyMode,
  selectedCharacterId,
  onSelectCharacter,
  messages,
  questCompleted,
  offTargetTurns,
  inspectorEnabled,
  sending,
  sendingCharacterId,
  onSendMessage,
  onCiteClick,
  onJumpToQuiz,
}: CharacterInterviewPanelProps) {
  const [input, setInput] = useState("");
  const chatBoxRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const box = chatBoxRef.current;
    if (!box || messages.length === 0) return;
    box.scrollTo({ top: box.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  const selectedCharacter =
    allCharacters.find((c) => c.id === selectedCharacterId) ?? allCharacters[0];

  const availableCharacters =
    studyMode === "quest"
      ? allCharacters.filter((c) => act.active_character_ids.includes(c.id))
      : allCharacters;

  const showHintBox =
    studyMode === "quest" && !questCompleted && offTargetTurns >= 2;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    setInput("");
    await onSendMessage(trimmed);
  };

  const handleSuggestedClick = async (charId: string, question: string) => {
    if (sending) return;
    if (charId !== selectedCharacterId) {
      onSelectCharacter(charId);
    }
    await onSendMessage(question, charId);
  };

  return (
    <div className="flex flex-col gap-2 lg:h-full lg:min-h-0">
      {/* Compact Character Selector Strip */}
      <div className="shrink-0 rounded-xl border border-[#e7dcc7] bg-[#fbf7ee] p-2.5">
        <div className="mb-1.5 flex items-center justify-between text-[11px] text-[#6b5d49]">
          <span className="font-bold text-[#3e3427]">訪談人物</span>
          <span>
            {studyMode === "quest" ? "本幕登場" : "全篇人物"}
          </span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {availableCharacters.map((ch) => {
            const isSelected = ch.id === selectedCharacter.id;
            const isTarget = act.exploration_quest.target_character_ids.includes(
              ch.id
            );
            return (
              <button
                key={ch.id}
                type="button"
                onClick={() => onSelectCharacter(ch.id)}
                className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-left text-xs transition ${
                  isSelected
                    ? "border-[#991b1b] bg-white shadow-xs ring-1 ring-[#991b1b]/20"
                    : "border-[#dfd2b9] bg-[#fffdf9] hover:border-[#b9a585]"
                }`}
              >
                <span
                  className="inline-flex h-5 w-5 items-center justify-center rounded-full font-classical text-[11px] font-bold text-white shadow-xs"
                  style={{ backgroundColor: ch.avatar_color }}
                >
                  {ch.name.slice(-1)}
                </span>
                <span className="font-bold text-[#1f1b16]">{ch.name}</span>
                {studyMode === "quest" && isTarget && (
                  <span className="rounded bg-amber-100 px-1 py-0.5 text-[9px] font-semibold text-amber-800">
                    任務
                  </span>
                )}
              </button>
            );
          })}
        </div>
        <p
          title={`${selectedCharacter.name}（${selectedCharacter.courtesy_or_title}）：${selectedCharacter.personality}`}
          className="mt-1.5 truncate rounded-md border border-[#eee3cf] bg-white/90 px-2.5 py-1 text-[11px] text-[#574d3e]"
        >
          <span className="font-bold text-[#1f1b16]">
            {selectedCharacter.name}
          </span>
          ：{selectedCharacter.personality}
        </p>
      </div>

      {/* Mode 1 Exploration Quest Card (Compact) */}
      {studyMode === "quest" && (
        <div
          className={`shrink-0 rounded-xl border px-3 py-2 transition ${
            questCompleted
              ? "border-teal-300 bg-teal-50/75"
              : "border-amber-300 bg-amber-50/70"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-1.5 text-xs font-bold text-[#1f1b16]">
              {questCompleted ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-teal-700" />
              ) : (
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-amber-700" />
              )}
              <span className="truncate">
                任務：{act.exploration_quest.title}
              </span>
            </div>
            {questCompleted ? (
              <button
                type="button"
                onClick={onJumpToQuiz}
                className="shrink-0 rounded-full bg-teal-700 px-2.5 py-0.5 text-[11px] font-semibold text-white shadow-xs hover:bg-teal-800 transition"
              >
                幕末小測驗 →
              </button>
            ) : (
              <span className="shrink-0 rounded-full bg-amber-200/80 px-2 py-0.5 text-[10px] font-semibold text-amber-950">
                進行中
              </span>
            )}
          </div>
          <p
            title={act.exploration_quest.description}
            className="mt-1 line-clamp-1 text-[11px] text-[#4f4537]"
          >
            {act.exploration_quest.description}
          </p>

          <div className="mt-1.5 flex flex-wrap gap-1">
            {act.exploration_quest.suggested_questions.map((sq, idx) => (
              <button
                key={`${sq.character_id}-${idx}`}
                type="button"
                disabled={sending}
                onClick={() =>
                  handleSuggestedClick(sq.character_id, sq.question)
                }
                className={`rounded-md border px-2 py-0.5 text-left text-[11px] transition ${
                  showHintBox
                    ? "border-amber-500 bg-amber-100/90 font-semibold text-amber-950 ring-1 ring-amber-400/50 hover:bg-amber-200"
                    : "border-[#dacbb0] bg-white text-[#463c2d] hover:border-amber-500 hover:bg-amber-50"
                }`}
              >
                💡 {sq.label}
              </button>
            ))}
          </div>

          {showHintBox && (
            <div className="mt-1.5 flex items-start gap-1.5 rounded-lg border border-amber-400 bg-white/95 px-2.5 py-1.5 text-[11px] text-amber-950">
              <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <div>
                <span className="font-semibold">提示：</span>
                {act.exploration_quest.hint}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Chat Transcript (Fills remaining height, scrolls internally) */}
      <div
        ref={chatBoxRef}
        className="flex-1 space-y-3 overflow-y-auto rounded-xl border border-[#e7dcc7] bg-white p-3.5 min-h-[240px] lg:min-h-0"
      >
        {messages.length === 0 && !sending ? (
          <div className="flex h-full flex-col items-center justify-center py-6 text-center text-xs text-[#7c6e59]">
            <div
              className="mb-2 flex h-10 w-10 items-center justify-center rounded-full font-classical text-base font-bold text-white shadow-xs"
              style={{ backgroundColor: selectedCharacter.avatar_color }}
            >
              {selectedCharacter.name.slice(-1)}
            </div>
            <p className="font-bold text-[#3e3427]">
              開始與「{selectedCharacter.name}」對話
            </p>
            <p className="mt-1 max-w-sm leading-relaxed">
              可直接問他此刻的心境與動機；若問未來還沒發生的事，角色也會依當時視角回答。
            </p>

            {/* Quick starters helpful in Free Mode as well */}
            {act.exploration_quest.suggested_questions.length > 0 && (
              <div className="mt-3 flex flex-wrap justify-center gap-1.5">
                {act.exploration_quest.suggested_questions
                  .slice(0, 2)
                  .map((sq, idx) => (
                    <button
                      key={`empty-sq-${idx}`}
                      type="button"
                      onClick={() =>
                        handleSuggestedClick(sq.character_id, sq.question)
                      }
                      className="inline-flex items-center gap-1 rounded-full border border-[#dfd2b9] bg-[#fbf7ee] px-3 py-1 text-[11px] font-medium text-[#4a3f30] transition hover:border-[#991b1b] hover:bg-amber-50"
                    >
                      <MessageCircle className="h-3 w-3 text-[#991b1b]" />
                      {sq.label}
                    </button>
                  ))}
              </div>
            )}
          </div>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className={`flex flex-col ${
                m.role === "user" ? "items-end" : "items-start"
              }`}
            >
              {m.role === "assistant" && (
                <div className="mb-1 flex items-center gap-1.5">
                  <span className="text-[11px] font-bold text-[#3e3427]">
                    {selectedCharacter.name}
                  </span>
                  <span className="rounded bg-amber-100/90 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                    AI 演繹
                  </span>
                </div>
              )}

              <div
                className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                  m.role === "user"
                    ? "bg-[#991b1b] text-white"
                    : "border border-[#e7dcc7] bg-[#fbf7ee] text-[#1f1b16]"
                }`}
              >
                <p className="whitespace-pre-wrap">
                  {renderFormattedText(m.content)}
                </p>

                {m.role === "assistant" &&
                  m.citedSegments &&
                  m.citedSegments.length > 0 && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-[#e7dcc7] pt-2 text-[11px]">
                      <span className="font-semibold text-[#6b5d49]">
                        原典依據：
                      </span>
                      {m.citedSegments.map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => onCiteClick(c.id, c.act_number)}
                          title={c.classical_text}
                          className="rounded-md bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-teal-800 border border-teal-300 hover:bg-teal-50 transition"
                        >
                          📜 {c.id} 跳至原文
                        </button>
                      ))}
                    </div>
                  )}
              </div>

              {inspectorEnabled && m.role === "assistant" && m.auditTrace && (
                <div className="mt-1.5 w-full max-w-[95%] rounded-xl border border-indigo-200 bg-indigo-50/70 p-2.5 text-[11px] text-indigo-950">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                    <span className="inline-flex items-center gap-1 text-indigo-900">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      AI 稽核檢視（Guardrail & Epistemic Trace）
                    </span>
                    <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] border border-indigo-200">
                      mode={m.auditTrace.llm_mode}
                    </span>
                  </div>
                  <div className="mt-1.5 grid grid-cols-1 gap-1 sm:grid-cols-2">
                    <div>
                      <span className="font-semibold">Stage 1 引據核對：</span>
                      <span className="font-mono">
                        {m.auditTrace.programmatic_citation_check}
                      </span>
                      {m.auditTrace.invalid_cited_ids_removed.length > 0 && (
                        <span className="ml-1 text-rose-700">
                          (移除：
                          {m.auditTrace.invalid_cited_ids_removed.join(", ")})
                        </span>
                      )}
                    </div>
                    <div>
                      <span className="font-semibold">Stage 2 防劇透檢查：</span>
                      <span
                        className={`font-mono font-semibold ${
                          m.auditTrace.spoiler_guardrail_status === "PASS"
                            ? "text-teal-700"
                            : "text-amber-700"
                        }`}
                      >
                        {m.auditTrace.spoiler_guardrail_status}
                      </span>{" "}
                      (重試={m.auditTrace.retry_count})
                    </div>
                    <div>
                      <span className="font-semibold">檢索策略：</span>
                      <span className="font-mono">
                        {m.auditTrace.epistemic_filter.retrieval_strategy}
                      </span>
                    </div>
                    <div>
                      <span className="font-semibold">可見範圍：</span>
                      {m.auditTrace.epistemic_filter.visible_segment_ids.length}{" "}
                      段原文 /{" "}
                      {m.auditTrace.epistemic_filter.visible_relation_count}{" "}
                      條關係邊
                    </div>
                  </div>
                  <div className="mt-1 text-indigo-800">
                    <span className="font-semibold">審核結論：</span>
                    {m.auditTrace.guardrail_reason}
                  </div>
                  {m.auditTrace.epistemic_filter.blocked_spoiler_facts.length >
                    0 && (
                    <div className="mt-1 flex items-start gap-1 text-[10px] text-amber-900">
                      <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                      <span>
                        本角色此幕封鎖情報：
                        {m.auditTrace.epistemic_filter.blocked_spoiler_facts.join(
                          "；"
                        )}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))
        )}

        {/* Animated Typing Indicator */}
        {sending && sendingCharacterId === selectedCharacter.id && (
          <div className="flex flex-col items-start">
            <span className="mb-1 text-[11px] font-bold text-[#3e3427]">
              {selectedCharacter.name}
            </span>
            <div className="inline-flex items-center gap-2 rounded-2xl border border-[#e7dcc7] bg-[#fbf7ee] px-3.5 py-2.5 text-xs text-[#6d5f4c]">
              <span className="flex gap-1">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#991b1b] [animation-delay:0ms]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#991b1b] [animation-delay:150ms]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#991b1b] [animation-delay:300ms]" />
              </span>
              {selectedCharacter.name}正在思索回話…
            </div>
          </div>
        )}
      </div>

      {/* Chat Input Box */}
      <div className="shrink-0">
        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
            placeholder={`向「${selectedCharacter.name}」發問（例如：為什麼這麼決定？）`}
            className="flex-1 rounded-xl border border-[#d6c7aa] bg-white px-3 py-2 text-sm text-[#1f1b16] placeholder-[#9c8c74] focus:border-[#991b1b] focus:outline-none focus:ring-2 focus:ring-[#991b1b]/15"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#991b1b] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#7f1d1d] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            送出
          </button>
        </form>
        <p className="mt-1 flex items-center gap-1 px-0.5 text-[10px] text-[#8a7a63]">
          <ScrollText className="h-3 w-3 shrink-0 text-[#991b1b]" />
          角色回覆為 AI 情境演繹（依當幕所知推演），考試原文請以左側為準。
        </p>
      </div>
    </div>
  );
}
