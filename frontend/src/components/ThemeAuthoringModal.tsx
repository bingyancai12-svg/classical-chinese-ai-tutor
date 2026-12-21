"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Cpu,
  FileCode2,
  FlaskConical,
  Laptop,
  RefreshCw,
  School,
  Shield,
  SlidersHorizontal,
  Terminal,
  X,
} from "lucide-react";
import { literaryApi } from "@/lib/api";
import type {
  LLMAuditLog,
  LLMProfile,
  LLMRuntimeConfig,
  LLMRuntimeUpdatePayload,
} from "@/types/literary";

interface SettingsAndGuideModalProps {
  open: boolean;
  onClose: () => void;
  llmMode: string;
  llmConfig: LLMRuntimeConfig | null;
  onSaveLLMConfig: (payload: LLMRuntimeUpdatePayload) => Promise<void>;
  inspectorEnabled: boolean;
  onToggleInspector: () => void;
  onReopenGuide: () => void;
  profileId?: string;
  themeId?: string;
}

const PROFILE_CARDS: Array<{
  id: LLMProfile;
  title: string;
  subtitle: string;
  badge: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    id: "ollama",
    title: "本機 Ollama",
    subtitle: "免費、免限流，連本機模型",
    badge: "推薦",
    icon: Laptop,
  },
  {
    id: "uedu",
    title: "學校 Uedu API",
    subtitle: "使用 .env 或臨時 API 金鑰",
    badge: "雲端",
    icon: School,
  },
  {
    id: "mock",
    title: "離線模擬驗證",
    subtitle: "免開模型與網路即可測試",
    badge: "Mock",
    icon: FlaskConical,
  },
];

export default function SettingsAndGuideModal({
  open,
  onClose,
  llmMode,
  llmConfig,
  onSaveLLMConfig,
  inspectorEnabled,
  onToggleInspector,
  onReopenGuide,
  profileId,
  themeId,
}: SettingsAndGuideModalProps) {
  const [modalTab, setModalTab] = useState<"config" | "logs">("config");
  const [teacherLogs, setTeacherLogs] = useState<LLMAuditLog[]>([]);
  const [logsLoading, setLogsLoading] = useState(false);
  const [logsError, setLogsError] = useState<string | null>(null);
  const [selectedProfile, setSelectedProfile] = useState<LLMProfile>("mock");
  const [ollamaUrl, setOllamaUrl] = useState("http://127.0.0.1:11434/v1");
  const [ollamaModel, setOllamaModel] = useState("qwen2.5:3b");
  const [ueduUrl, setUeduUrl] = useState("https://code.uedu.tw/v1");
  const [ueduModel, setUeduModel] = useState("uedu-code");
  const [ueduApiKey, setUeduApiKey] = useState("");
  const [discoveredModels, setDiscoveredModels] = useState<string[]>([]);
  const [discoverMsg, setDiscoverMsg] = useState<string | null>(null);
  const [discovering, setDiscovering] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !llmConfig) return;
    setSelectedProfile(llmConfig.llm_profile);
    setOllamaUrl(llmConfig.ollama_base_url || "http://127.0.0.1:11434/v1");
    setOllamaModel(llmConfig.ollama_model || "qwen2.5:3b");
    setUeduUrl(llmConfig.uedu_base_url || "https://code.uedu.tw/v1");
    setUeduModel(llmConfig.uedu_model || "uedu-code");
    setUeduApiKey("");
    setSaveError(null);
    setDiscoverMsg(null);
  }, [open, llmConfig]);

  const loadTeacherLogs = async () => {
    setLogsLoading(true);
    setLogsError(null);
    try {
      const data = await literaryApi.getTeacherLogs({
        profile_id: profileId,
        theme_id: themeId,
        limit: 50,
      });
      setTeacherLogs(data);
    } catch (err) {
      setLogsError(err instanceof Error ? err.message : "讀取 Log 失敗");
    } finally {
      setLogsLoading(false);
    }
  };

  useEffect(() => {
    if (open && modalTab === "logs") {
      void loadTeacherLogs();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, modalTab, profileId, themeId]);

  if (!open) return null;

  const activeLabel =
    llmConfig?.llm_profile === "ollama"
      ? `本機 Ollama (${llmConfig.active_model})`
      : llmConfig?.llm_profile === "uedu"
      ? `學校 Uedu API (${llmConfig.active_model})`
      : llmMode === "mock"
      ? "離線模擬驗證模式 (mock)"
      : "即時連線模式 (live)";

  const handleDiscoverOllama = async () => {
    setDiscovering(true);
    setDiscoverMsg(null);
    try {
      const res = await literaryApi.discoverOllamaModels(ollamaUrl);
      if (res.reachable) {
        setDiscoveredModels(res.models);
        if (res.models.length > 0 && !res.models.includes(ollamaModel)) {
          setOllamaModel(res.models[0]);
        }
        setDiscoverMsg(
          res.models.length > 0
            ? `已偵測到 ${res.models.length} 個本機模型，點下方標籤即可選用。`
            : "Ollama 服務已啟動，但尚未下載模型（可先執行 ollama pull qwen2.5:3b）。"
        );
      } else {
        setDiscoveredModels([]);
        setDiscoverMsg(res.error ?? "無法連線本機 Ollama 服務。");
      }
    } catch (err) {
      setDiscoverMsg(
        err instanceof Error ? err.message : "偵測本機 Ollama 失敗。"
      );
    } finally {
      setDiscovering(false);
    }
  };

  const handleApplyLLM = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveError(null);
    try {
      await onSaveLLMConfig({
        llm_profile: selectedProfile,
        ollama_base_url: ollamaUrl.trim(),
        ollama_model: ollamaModel.trim(),
        uedu_base_url: ueduUrl.trim(),
        uedu_model: ueduModel.trim(),
        uedu_api_key: ueduApiKey.trim() || undefined,
      });
      setUeduApiKey("");
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "套用設定失敗");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] p-6 shadow-xl">
        <div className="flex items-center justify-between border-b border-[#e9dec8] pb-3.5">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5 text-[#991b1b]" />
            <h3 className="font-classical text-lg font-bold text-[#1f1b16]">
              教師／評審後台
            </h3>
            <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-800 border border-indigo-200">
              僅限教師端
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#6b5d49] transition hover:bg-[#f2eadc]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-3 flex gap-1.5 rounded-xl border border-[#dfd2b9] bg-[#f4ecdc] p-1 text-xs">
          <button
            type="button"
            onClick={() => setModalTab("config")}
            className={`flex-1 rounded-lg px-3 py-1.5 font-semibold transition ${
              modalTab === "config"
                ? "bg-white text-[#991b1b] shadow-xs"
                : "text-[#5c5346] hover:text-[#1f1b16]"
            }`}
          >
            模型與主題設定
          </button>
          <button
            type="button"
            onClick={() => setModalTab("logs")}
            className={`flex-1 rounded-lg px-3 py-1.5 font-semibold transition ${
              modalTab === "logs"
                ? "bg-white text-[#991b1b] shadow-xs"
                : "text-[#5c5346] hover:text-[#1f1b16]"
            }`}
          >
            LLM Log 稽核
          </button>
        </div>

        {modalTab === "logs" ? (
          <div className="mt-4 space-y-3 text-xs text-[#463c2d]">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-[#1f1b16]">
                Prompt／Raw／清洗差異與規則命中紀錄（不含 API Key）
              </span>
              <button
                type="button"
                onClick={loadTeacherLogs}
                disabled={logsLoading}
                className="inline-flex items-center gap-1 rounded-lg border border-[#d6c7aa] bg-white px-2.5 py-1 font-semibold hover:bg-[#fbf7ee] disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${logsLoading ? "animate-spin" : ""}`}
                />
                重新整理
              </button>
            </div>
            {logsError && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-800">
                {logsError}
              </div>
            )}
            {!logsLoading && teacherLogs.length === 0 ? (
              <div className="rounded-xl border border-[#e7dcc7] bg-[#fbf7ee] p-6 text-center text-[#7c6e59]">
                目前尚無 LLM 稽核紀錄。
              </div>
            ) : (
              <div className="space-y-2.5">
                {teacherLogs.map((log) => (
                  <div
                    key={log.id}
                    className="rounded-xl border border-[#dfd2b9] bg-[#fbf7ee] p-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-[#1f1b16]">
                        #{log.id} · 第 {log.act_number} 幕 ·{" "}
                        {log.channel === "character"
                          ? `角色 (${log.character_id || "-"})`
                          : "導師"}
                      </span>
                      <span className="font-mono text-[10px] text-[#6d5f4c]">
                        {log.provider_mode} / {log.model} ·{" "}
                        {log.created_at.slice(0, 19).replace("T", " ")}
                      </span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {log.triggered_rules.length === 0 ? (
                        <span className="rounded-full bg-teal-100 px-2 py-0.5 text-[10px] font-semibold text-teal-900">
                          PASS（未觸發攔截）
                        </span>
                      ) : (
                        log.triggered_rules.map((r, i) => (
                          <span
                            key={`${log.id}-r-${i}`}
                            className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-900"
                          >
                            {r}
                          </span>
                        ))
                      )}
                      {log.raw_reply !== log.cleaned_reply && (
                        <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-semibold text-rose-900">
                          清洗／護欄有差異
                        </span>
                      )}
                    </div>
                    <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <div className="rounded-lg border border-[#e7dcc7] bg-white p-2">
                        <div className="mb-1 text-[10px] font-bold text-[#6d5f4c]">
                          原始回覆（Raw）
                        </div>
                        <p className="whitespace-pre-wrap text-[11px]">
                          {log.raw_reply || "（空）"}
                        </p>
                      </div>
                      <div className="rounded-lg border border-[#e7dcc7] bg-white p-2">
                        <div className="mb-1 text-[10px] font-bold text-[#6d5f4c]">
                          清洗後回覆（Cleaned）
                        </div>
                        <p className="whitespace-pre-wrap text-[11px]">
                          {log.cleaned_reply || "（空）"}
                        </p>
                      </div>
                    </div>
                    {log.calls.length > 0 && (
                      <div className="mt-2 space-y-1.5">
                        {log.calls.map((c, ci) => (
                          <details
                            key={`${log.id}-c-${ci}`}
                            className="rounded-lg border border-[#dfd2b9] bg-white px-2.5 py-1.5"
                          >
                            <summary className="cursor-pointer font-mono text-[10px] font-semibold text-indigo-900">
                              呼叫明細：{c.stage}（
                              {c.cleaned_diff ? "解析有清洗差異" : "一致"}）
                            </summary>
                            <div className="mt-1.5 space-y-1.5 text-[10px]">
                              <div>
                                <div className="font-bold text-[#5c5346]">
                                  System Prompt
                                </div>
                                <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded bg-stone-50 p-1.5 font-mono">
                                  {c.system_prompt}
                                </pre>
                              </div>
                              <div>
                                <div className="font-bold text-[#5c5346]">
                                  User Prompt
                                </div>
                                <pre className="max-h-28 overflow-auto whitespace-pre-wrap rounded bg-stone-50 p-1.5 font-mono">
                                  {c.user_prompt}
                                </pre>
                              </div>
                              <div>
                                <div className="font-bold text-[#5c5346]">
                                  Raw Response
                                </div>
                                <pre className="max-h-28 overflow-auto whitespace-pre-wrap rounded bg-stone-50 p-1.5 font-mono">
                                  {c.raw_response}
                                </pre>
                              </div>
                              <div>
                                <div className="font-bold text-[#5c5346]">
                                  Cleaned JSON
                                </div>
                                <pre className="max-h-28 overflow-auto whitespace-pre-wrap rounded bg-stone-50 p-1.5 font-mono">
                                  {c.cleaned_response}
                                </pre>
                              </div>
                            </div>
                          </details>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
        <div className="mt-4 space-y-5 text-sm leading-relaxed text-[#463c2d]">
          {/* Unified Runtime LLM Engine Switcher */}
          <form
            onSubmit={handleApplyLLM}
            className="rounded-xl border border-[#dfd2b9] bg-[#fbf7ee] p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 font-bold text-[#1f1b16]">
                <Cpu className="h-4 w-4 text-[#991b1b]" />
                AI 模型與連線方式（免重啟即時切換）
              </div>
              <span className="rounded-full border border-[#dfd2b9] bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#5c5346]">
                目前：{activeLabel}
              </span>
            </div>

            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
              {PROFILE_CARDS.map((card) => {
                const Icon = card.icon;
                const active = selectedProfile === card.id;
                return (
                  <button
                    key={card.id}
                    type="button"
                    onClick={() => {
                      setSelectedProfile(card.id);
                      setSaveError(null);
                    }}
                    className={`flex flex-col items-start rounded-xl border p-3 text-left transition ${
                      active
                        ? "border-[#991b1b] bg-white ring-2 ring-[#991b1b]/20 shadow-xs"
                        : "border-[#e3d7c1] bg-white/70 hover:border-[#b9a585] hover:bg-white"
                    }`}
                  >
                    <div className="flex w-full items-center justify-between gap-1">
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1f1b16]">
                        <Icon className="h-3.5 w-3.5 text-[#991b1b]" />
                        {card.title}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                          active
                            ? "bg-[#991b1b] text-white"
                            : "bg-[#f2eadc] text-[#6d5f4c]"
                        }`}
                      >
                        {card.badge}
                      </span>
                    </div>
                    <span className="mt-1 text-[11px] text-[#6d5f4c]">
                      {card.subtitle}
                    </span>
                  </button>
                );
              })}
            </div>

            {selectedProfile === "ollama" && (
              <div className="mt-3 space-y-2.5 rounded-xl border border-[#e7dcc7] bg-white p-3 text-xs">
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <label className="block">
                    <span className="font-semibold text-[#3e3427]">
                      Ollama 位址（Base URL）
                    </span>
                    <input
                      type="text"
                      value={ollamaUrl}
                      onChange={(e) => setOllamaUrl(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-[#d6c7aa] bg-[#fffdf9] px-2.5 py-1.5 font-mono text-xs focus:border-[#991b1b] focus:outline-none"
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-[#3e3427]">
                      模型名稱
                    </span>
                    <input
                      type="text"
                      value={ollamaModel}
                      onChange={(e) => setOllamaModel(e.target.value)}
                      placeholder="例如 qwen2.5:3b"
                      className="mt-1 w-full rounded-lg border border-[#d6c7aa] bg-[#fffdf9] px-2.5 py-1.5 font-mono text-xs focus:border-[#991b1b] focus:outline-none"
                    />
                  </label>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={discovering}
                    onClick={handleDiscoverOllama}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#d6c7aa] bg-[#fbf7ee] px-2.5 py-1 text-[11px] font-semibold text-[#4a3f30] transition hover:bg-[#f2eadc] disabled:opacity-50"
                  >
                    <RefreshCw
                      className={`h-3 w-3 ${discovering ? "animate-spin" : ""}`}
                    />
                    {discovering ? "偵測中..." : "偵測本機 Ollama 模型"}
                  </button>
                  {discoverMsg && (
                    <span className="text-[11px] text-[#5c5346]">
                      {discoverMsg}
                    </span>
                  )}
                </div>

                {discoveredModels.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {discoveredModels.map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setOllamaModel(m)}
                        className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold transition ${
                          ollamaModel === m
                            ? "border-[#991b1b] bg-[#fef2f2] text-[#991b1b]"
                            : "border-[#dfd2b9] bg-[#fbf7ee] text-[#4a3f30] hover:border-[#b9a585]"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {selectedProfile === "uedu" && (
              <div className="mt-3 space-y-2.5 rounded-xl border border-[#e7dcc7] bg-white p-3 text-xs">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold">
                  <CheckCircle2
                    className={`h-3.5 w-3.5 ${
                      llmConfig?.has_uedu_api_key
                        ? "text-teal-700"
                        : "text-amber-600"
                    }`}
                  />
                  {llmConfig?.has_uedu_api_key ? (
                    <span className="text-teal-800">
                      {llmConfig.uedu_key_source === "runtime"
                        ? "已套用本次臨時輸入的 Uedu API Key（不落盤保存）。"
                        : "已從後端 .env 載入有效的 Uedu API Key（留空下方欄位即可沿用）。"}
                    </span>
                  ) : (
                    <span className="text-amber-800">
                      目前 .env 尚未設定有效 API Key，切換前請在下方輸入臨時金鑰或先更新 .env。
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <label className="block">
                    <span className="font-semibold text-[#3e3427]">
                      Uedu Base URL
                    </span>
                    <input
                      type="text"
                      value={ueduUrl}
                      onChange={(e) => setUeduUrl(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-[#d6c7aa] bg-[#fffdf9] px-2.5 py-1.5 font-mono text-xs focus:border-[#991b1b] focus:outline-none"
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-[#3e3427]">
                      模型名稱
                    </span>
                    <input
                      type="text"
                      value={ueduModel}
                      onChange={(e) => setUeduModel(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-[#d6c7aa] bg-[#fffdf9] px-2.5 py-1.5 font-mono text-xs focus:border-[#991b1b] focus:outline-none"
                    />
                  </label>
                </div>

                <label className="block">
                  <span className="font-semibold text-[#3e3427]">
                    臨時覆寫 API Key（選填，留空則沿用 .env）
                  </span>
                  <input
                    type="password"
                    value={ueduApiKey}
                    onChange={(e) => setUeduApiKey(e.target.value)}
                    placeholder={
                      llmConfig?.has_uedu_api_key
                        ? "已載入（如需替換再輸入）"
                        : "輸入有效 Uedu API Key..."
                    }
                    className="mt-1 w-full rounded-lg border border-[#d6c7aa] bg-[#fffdf9] px-2.5 py-1.5 font-mono text-xs focus:border-[#991b1b] focus:outline-none"
                  />
                </label>
              </div>
            )}

            {selectedProfile === "mock" && (
              <div className="mt-3 rounded-xl border border-[#e7dcc7] bg-white px-3 py-2.5 text-xs text-[#5c5346]">
                離線模擬模式會使用系統內建的情境推演與防劇透示範資料，不消耗額度，也不需要開啟本機模型。
              </div>
            )}

            {saveError && (
              <div className="mt-2.5 rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-900">
                ⚠️ {saveError}
              </div>
            )}

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] text-[#6d5f4c]">
                命令列也已統一為單一參數：
                <code className="ml-1 rounded bg-[#efe7d6] px-1.5 py-0.5 font-mono text-[10px] text-[#3e3427]">
                  backend\run_server.py --profile {selectedProfile}
                </code>
              </span>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-[#991b1b] px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-[#7f1d1d] disabled:opacity-50"
              >
                {saving ? "套用中..." : "套用模型設定"}
              </button>
            </div>
          </form>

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
                  {activeLabel}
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
        )}
      </div>
    </div>
  );
}
