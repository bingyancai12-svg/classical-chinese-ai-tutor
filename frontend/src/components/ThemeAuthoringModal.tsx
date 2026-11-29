"use client";

import React from "react";
import {
  FileCode2,
  Shield,
  SlidersHorizontal,
  Terminal,
  X,
} from "lucide-react";

interface SettingsAndGuideModalProps {
  open: boolean;
  onClose: () => void;
  llmMode: string;
  inspectorEnabled: boolean;
  onToggleInspector: () => void;
  onReopenGuide: () => void;
}

export default function SettingsAndGuideModal({
  open,
  onClose,
  llmMode,
  inspectorEnabled,
  onToggleInspector,
  onReopenGuide,
}: SettingsAndGuideModalProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] p-6 shadow-xl">
        <div className="flex items-center justify-between border-b border-[#e9dec8] pb-3.5">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5 text-[#991b1b]" />
            <h3 className="font-classical text-lg font-bold text-[#1f1b16]">
              系統設定與教師擴充指南
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#6b5d49] transition hover:bg-[#f2eadc]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-5 text-sm leading-relaxed text-[#463c2d]">
          {/* AI Inspector & Demo Controls */}
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-1.5 font-bold text-indigo-950">
                  <Shield className="h-4 w-4 text-indigo-700" />
                  AI 安全稽核檢視模式（評審／教師展示用）
                </div>
                <p className="mt-1 text-xs text-indigo-900/80">
                  開啟後，每則角色對話下方會顯示 Stage 1 原典引據核對、Stage 2 防劇透 Guardrail 攔截紀錄與當幕認知隔離範圍。
                </p>
              </div>
              <button
                type="button"
                onClick={onToggleInspector}
                className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
                  inspectorEnabled
                    ? "bg-indigo-600 text-white shadow-xs hover:bg-indigo-700"
                    : "border border-indigo-300 bg-white text-indigo-900 hover:bg-indigo-100"
                }`}
              >
                {inspectorEnabled ? "已開啟稽核面板" : "目前已關閉（點擊開啟）"}
              </button>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-indigo-200/70 pt-2.5 text-xs text-indigo-900">
              <span>
                目前後端推論引擎：
                <code className="ml-1 rounded bg-white px-2 py-0.5 font-mono font-semibold border border-indigo-200">
                  {llmMode === "mock"
                    ? "離線模擬驗證模式 (mock)"
                    : "Uedu API 即時連線模式 (live)"}
                </code>
              </span>
              <button
                type="button"
                onClick={() => {
                  onReopenGuide();
                  onClose();
                }}
                className="font-semibold text-[#991b1b] underline-offset-2 hover:underline"
              >
                重新顯示首頁新手導覽 →
              </button>
            </div>
          </div>

          {/* Authoring New Themes */}
          <div className="rounded-xl border border-[#e7dcc7] bg-[#fbf7ee] p-4">
            <div className="flex items-center gap-1.5 font-bold text-[#1f1b16]">
              <FileCode2 className="h-4 w-4 text-[#991b1b]" />
              無改碼擴充新文學主題（宣告式主題包架構）
            </div>
            <p className="mt-1.5 text-xs text-[#5c5346]">
              想加入〈赤壁賦〉、〈出師表〉、〈燭之武退秦師〉或〈師說〉時，只需準備必填的分幕原文、語譯、詞注與題庫；人物關係網（KG）與名家賞析為選填增強項。
            </p>

            <div className="mt-3 rounded-xl bg-[#1f1b16] p-3.5 text-xs text-stone-100">
              <div className="mb-1.5 flex items-center gap-1.5 font-semibold text-amber-300">
                <Terminal className="h-3.5 w-3.5" />
                使用 AI 輔助建置工具產生新主題草稿：
              </div>
              <pre className="overflow-x-auto font-mono leading-relaxed text-stone-200">
{`python backend/tools/author_theme.py \\
  --input chibifu.txt \\
  --theme-id chibifu \\
  --title 赤壁賦 \\
  --author "蘇軾（北宋）" \\
  --output themes/chibifu/theme.json

python backend/tools/validate_theme.py themes/chibifu/theme.json`}
              </pre>
            </div>

            <p className="mt-2.5 text-xs text-[#6d5f4c]">
              空白範本與 JSON Schema 位於{" "}
              <code className="rounded bg-[#efe7d6] px-1.5 py-0.5 font-mono">
                themes/_template/
              </code>
              ，新增後重新整理頁面即可於主題選單切換。
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
