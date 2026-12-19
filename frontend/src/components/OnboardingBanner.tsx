"use client";

import React from "react";
import {
  BookOpenCheck,
  MessageCircle,
  ScrollText,
  Sparkles,
  ChevronUp,
} from "lucide-react";
import type { StudyMode } from "@/types/literary";

interface OnboardingBannerProps {
  title: string;
  era: string;
  summary: string;
  studyMode: StudyMode;
  onDismiss: () => void;
}

export default function OnboardingBanner({
  title,
  era,
  summary,
  studyMode,
  onDismiss,
}: OnboardingBannerProps) {
  return (
    <div className="relative shrink-0 overflow-hidden rounded-2xl border border-[#dfd2b9] bg-gradient-to-br from-[#fffdf9] via-[#fbf5e8] to-[#f7ecdb] p-4 shadow-xs">
      <button
        type="button"
        onClick={onDismiss}
        title="收合導覽"
        className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-[#756550] transition hover:bg-[#eadec7] hover:text-[#1f1b16]"
      >
        <ChevronUp className="h-3.5 w-3.5" />
        收合
      </button>

      <div className="pr-14">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-[#991b1b]/10 px-2.5 py-0.5 text-[11px] font-bold text-[#991b1b]">
          <Sparkles className="h-3.5 w-3.5" />
          《{title}》跨時空研讀導覽 · {era}
        </div>
        <p className="mt-2 text-sm leading-relaxed text-[#3e3427]">
          {summary}
        </p>

        {/* 3-Step Friendly Walkthrough */}
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#e3d6be] bg-white/85 px-2.5 py-1.5 font-medium text-[#4a3f30]">
            <ScrollText className="h-3.5 w-3.5 text-[#991b1b]" />
            1. 讀左側原典、點擊底線詞彙看考點
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#e3d6be] bg-white/85 px-2.5 py-1.5 font-medium text-[#4a3f30]">
            <MessageCircle className="h-3.5 w-3.5 text-amber-700" />
            2. 隨時 1對1 問人物動機（附原文出處）
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#e3d6be] bg-white/85 px-2.5 py-1.5 font-medium text-[#4a3f30]">
            <BookOpenCheck className="h-3.5 w-3.5 text-teal-700" />
            3.{" "}
            {studyMode === "quest"
              ? "完成每幕檢核題解鎖下一幕"
              : "自由逛遍五幕後做學測總測驗"}
          </span>
        </div>
      </div>
    </div>
  );
}
