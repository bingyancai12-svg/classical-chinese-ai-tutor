"use client";

import React, { useMemo, useState } from "react";
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Lock,
  ScrollText,
  Sparkles,
} from "lucide-react";
import type {
  Act,
  StudyMode,
  TextSegment,
  VocabAnnotation,
} from "@/types/literary";

interface ClassicalStageProps {
  act: Act;
  totalActs: number;
  studyMode: StudyMode;
  highestUnlockedAct: number;
  highlightedSegmentId: string | null;
  questCompleted: boolean;
  quizPassed: boolean;
  onSelectAct: (actNumber: number) => void;
}

const CATEGORY_COLORS: Record<string, string> = {
  一詞多義: "bg-amber-100 text-amber-900 border-amber-300",
  詞類活用: "bg-rose-100 text-rose-900 border-rose-300",
  成語典故: "bg-teal-100 text-teal-900 border-teal-300",
  重要詞義: "bg-stone-100 text-stone-800 border-stone-300",
  人物性格與敘事筆法: "bg-indigo-100 text-indigo-900 border-indigo-300",
};

function renderAnnotatedText(
  segment: TextSegment,
  selectedTerm: { segmentId: string; term: string } | null,
  onSelectAnnotation: (segmentId: string, ann: VocabAnnotation) => void
) {
  const text = segment.classical_text;
  if (!segment.annotations.length) {
    return <span>{text}</span>;
  }

  const matches: Array<{
    start: number;
    end: number;
    ann: VocabAnnotation;
  }> = [];

  for (const ann of segment.annotations) {
    const idx = text.indexOf(ann.term);
    if (idx === -1) continue;
    const overlaps = matches.some(
      (m) => !(idx + ann.term.length <= m.start || idx >= m.end)
    );
    if (!overlaps) {
      matches.push({ start: idx, end: idx + ann.term.length, ann });
    }
  }

  matches.sort((a, b) => a.start - b.start);

  const nodes: React.ReactNode[] = [];
  let cursor = 0;

  matches.forEach((m, i) => {
    if (m.start > cursor) {
      nodes.push(<span key={`t-${i}`}>{text.slice(cursor, m.start)}</span>);
    }
    const isActive =
      selectedTerm?.segmentId === segment.id &&
      selectedTerm?.term === m.ann.term;
    nodes.push(
      <button
        key={`a-${i}`}
        type="button"
        onClick={() => onSelectAnnotation(segment.id, m.ann)}
        title={`點擊查看「${m.ann.term}」學測解析（${m.ann.category}）`}
        className={`mx-0.5 inline rounded-md px-1 py-0.5 underline decoration-2 underline-offset-4 transition-all ${
          isActive
            ? "bg-amber-200 text-amber-950 decoration-red-700 ring-2 ring-amber-500"
            : "bg-amber-50/90 text-stone-900 decoration-amber-600/75 hover:bg-amber-100"
        }`}
      >
        {text.slice(m.start, m.end)}
      </button>
    );
    cursor = m.end;
  });

  if (cursor < text.length) {
    nodes.push(<span key="tail">{text.slice(cursor)}</span>);
  }
  return <>{nodes}</>;
}

export default function ClassicalStage({
  act,
  totalActs,
  studyMode,
  highestUnlockedAct,
  highlightedSegmentId,
  questCompleted,
  quizPassed,
  onSelectAct,
}: ClassicalStageProps) {
  const [showTranslations, setShowTranslations] = useState(true);
  const [activeAnn, setActiveAnn] = useState<{
    segmentId: string;
    ann: VocabAnnotation;
  } | null>(null);

  const nextActNumber = act.act_number + 1;
  const canGoNext =
    nextActNumber <= totalActs &&
    (studyMode === "free" || nextActNumber <= highestUnlockedAct);

  const allActAnnotations = useMemo(() => {
    return act.segments.flatMap((s) =>
      s.annotations.map((ann) => ({ segmentId: s.id, ann }))
    );
  }, [act]);

  const jumpToTerm = (segmentId: string, ann: VocabAnnotation) => {
    setActiveAnn({ segmentId, ann });
    const el = document.getElementById(`segment-${segmentId}`);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  return (
    <section className="flex flex-col rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] shadow-sm">
      {/* Stage Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e9dec8] bg-[#f7f1e3] px-5 py-4 rounded-t-2xl">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-[#991b1b] px-2.5 py-0.5 text-[11px] font-semibold text-white">
              <ScrollText className="h-3.5 w-3.5" />
              史記原典
            </span>
            <span className="text-xs font-medium text-[#6c5f4c]">
              第 {act.act_number} 幕 / 共 {totalActs} 幕
            </span>
          </div>
          <h2 className="mt-1.5 font-classical text-xl font-bold text-[#1f1b16]">
            {act.title}
          </h2>
        </div>

        <button
          type="button"
          onClick={() => setShowTranslations((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#d6c7aa] bg-white px-3.5 py-2 text-xs font-semibold text-[#4a3f30] shadow-xs transition hover:bg-[#f6efe0]"
        >
          {showTranslations ? (
            <>
              <EyeOff className="h-3.5 w-3.5" />
              暫隱語譯（專讀古文）
            </>
          ) : (
            <>
              <Eye className="h-3.5 w-3.5" />
              顯示白話語譯
            </>
          )}
        </button>
      </div>

      {/* Act Setting & Vocabulary Quick Strip */}
      <div className="border-b border-[#efe6d4] bg-[#fbf7ee] px-5 py-3.5 text-sm text-[#4f4537]">
        <p className="text-xs font-semibold text-[#7c2d12]">
          情境背景：{act.setting}
        </p>
        <p className="mt-1 text-xs leading-relaxed text-[#5c5346]">
          {act.summary}
        </p>

        {allActAnnotations.length > 0 && (
          <div className="mt-3 border-t border-[#ece1cc] pt-2.5">
            <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-[#6b5d49]">
              <BookOpen className="h-3.5 w-3.5 text-amber-700" />
              本幕學測必考詞彙快覽（點擊直接定位並展開解析）：
            </div>
            <div className="flex flex-wrap gap-1.5">
              {allActAnnotations.map(({ segmentId, ann }, idx) => {
                const isSelected =
                  activeAnn?.segmentId === segmentId &&
                  activeAnn?.ann.term === ann.term;
                return (
                  <button
                    key={`${segmentId}-${ann.term}-${idx}`}
                    type="button"
                    onClick={() => jumpToTerm(segmentId, ann)}
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition ${
                      isSelected
                        ? "border-[#991b1b] bg-[#991b1b] text-white"
                        : "border-[#dfd2b9] bg-white text-[#4a3f30] hover:border-amber-500 hover:bg-amber-50"
                    }`}
                  >
                    {ann.term}
                    <span className="ml-1 opacity-75 text-[10px]">
                      · {ann.category}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {act.act_commentary && (
          <div className="mt-2.5 rounded-lg border border-teal-200 bg-teal-50/70 p-2.5 text-xs text-teal-950">
            <span className="font-semibold">📚 幕級賞析：</span>
            {act.act_commentary.content}
            <div className="mt-1 text-[11px] text-teal-700">
              出處：{act.act_commentary.source}
            </div>
          </div>
        )}
      </div>

      {/* Canonical Segments List */}
      <div className="flex-1 space-y-4 p-5">
        {act.segments.map((seg, idx) => {
          const isHighlighted = highlightedSegmentId === seg.id;
          return (
            <article
              key={seg.id}
              id={`segment-${seg.id}`}
              className={`scroll-mt-28 rounded-xl border p-4.5 transition-all duration-300 ${
                isHighlighted
                  ? "border-amber-600 bg-amber-50/75 ring-2 ring-amber-400 shadow-md"
                  : "border-[#e7dcc7] bg-white hover:border-[#d3c1a0]"
              }`}
            >
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-[#f2eadc] px-2 py-0.5 text-xs font-bold text-[#6b4c24]">
                    段落 {String(idx + 1).padStart(2, "0")}
                  </span>
                  <span className="text-xs font-bold text-[#991b1b]">
                    {seg.speaker}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {isHighlighted && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-600 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                      <Sparkles className="h-3 w-3" />
                      引據定位
                    </span>
                  )}
                  <span className="font-mono text-[10px] text-[#9b8b73]">
                    {seg.id}
                  </span>
                </div>
              </div>

              <p className="font-classical text-[17.5px] leading-[2.05] tracking-wide text-[#1f1b16]">
                {renderAnnotatedText(
                  seg,
                  activeAnn
                    ? { segmentId: activeAnn.segmentId, term: activeAnn.ann.term }
                    : null,
                  (segmentId, ann) => {
                    if (
                      activeAnn?.segmentId === segmentId &&
                      activeAnn.ann.term === ann.term
                    ) {
                      setActiveAnn(null);
                    } else {
                      setActiveAnn({ segmentId, ann });
                    }
                  }
                )}
              </p>

              {/* Inline Selected Annotation Card */}
              {activeAnn && activeAnn.segmentId === seg.id && (
                <div className="mt-3.5 rounded-xl border border-amber-300 bg-amber-50/90 p-3.5 text-sm shadow-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-classical text-base font-bold text-[#7c2d12]">
                        「{activeAnn.ann.term}」
                      </span>
                      {activeAnn.ann.reading && (
                        <span className="rounded-md bg-white px-2 py-0.5 text-xs font-medium text-[#5c5346] border border-amber-200">
                          音：{activeAnn.ann.reading}
                        </span>
                      )}
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                          CATEGORY_COLORS[activeAnn.ann.category] ||
                          "bg-stone-100 text-stone-800"
                        }`}
                      >
                        {activeAnn.ann.category}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveAnn(null)}
                      className="text-xs font-medium text-[#7a6b55] hover:text-stone-900"
                    >
                      收合
                    </button>
                  </div>
                  <p className="mt-2 text-[13px] leading-relaxed text-stone-800">
                    {activeAnn.ann.explanation}
                  </p>
                  {activeAnn.ann.exam_tip && (
                    <p className="mt-1.5 text-xs font-medium text-[#991b1b]">
                      📌 學測延伸考點：{activeAnn.ann.exam_tip}
                    </p>
                  )}
                </div>
              )}

              {showTranslations && (
                <div className="mt-3.5 border-t border-dashed border-[#eadfce] pt-2.5 text-[13.5px] leading-relaxed text-[#5c5346]">
                  <span className="mr-1.5 rounded bg-[#f5efe2] px-1.5 py-0.5 text-[11px] font-semibold text-[#7b6a53]">
                    語譯
                  </span>
                  {seg.modern_translation}
                </div>
              )}

              {seg.commentary && (
                <div className="mt-3 rounded-lg border border-teal-200 bg-teal-50/60 p-3 text-xs leading-relaxed text-teal-950">
                  <span className="font-semibold">📖 名家賞析：</span>
                  {seg.commentary.content}
                  <div className="mt-1 text-[11px] font-medium text-teal-700">
                    出處來源：{seg.commentary.source}
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </div>

      {/* Stage Footer Navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#e9dec8] bg-[#f7f1e3] px-5 py-3.5 rounded-b-2xl">
        <button
          type="button"
          disabled={act.act_number <= 1}
          onClick={() => onSelectAct(act.act_number - 1)}
          className="inline-flex items-center gap-1 rounded-xl border border-[#d6c7aa] bg-white px-3.5 py-2 text-xs font-semibold text-[#4a3f30] transition hover:bg-[#f2eadc] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronLeft className="h-4 w-4" />
          上一幕
        </button>

        <div className="text-center text-xs text-[#615542]">
          {studyMode === "quest" ? (
            act.act_number === totalActs ? (
              <span>已至最終幕，完成任務與測驗即可取得完整四維度報告</span>
            ) : canGoNext ? (
              <span className="font-semibold text-teal-800">
                ✅ 第 {nextActNumber} 幕已解鎖，可前往下一幕
              </span>
            ) : (
              <span>
                本幕進度：探索任務 {questCompleted ? "✅" : "⏳"} · 學測檢核{" "}
                {quizPassed ? "✅" : "⏳"}
              </span>
            )
          ) : (
            <span>📖 自由閱讀模式：五幕可任意切換瀏覽</span>
          )}
        </div>

        <button
          type="button"
          disabled={!canGoNext}
          onClick={() => onSelectAct(nextActNumber)}
          className="inline-flex items-center gap-1 rounded-xl bg-[#991b1b] px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-[#7f1d1d] disabled:cursor-not-allowed disabled:bg-stone-300 disabled:text-stone-600"
        >
          {act.act_number === totalActs ? (
            "已至最終幕"
          ) : canGoNext ? (
            <>
              前往第 {nextActNumber} 幕
              <ChevronRight className="h-4 w-4" />
            </>
          ) : (
            <>
              <Lock className="h-3.5 w-3.5" />
              待完成本幕解鎖
            </>
          )}
        </button>
      </div>
    </section>
  );
}
