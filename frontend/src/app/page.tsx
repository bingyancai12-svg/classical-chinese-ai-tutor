"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BookOpen,
  BookOpenCheck,
  Check,
  ChevronDown,
  Compass,
  Cpu,
  GraduationCap,
  Lock,
  MessageSquare,
  Network,
  RotateCcw,
  ScrollText,
  Settings,
  Target,
  UserPlus,
} from "lucide-react";
import { literaryApi } from "@/lib/api";
import type {
  LLMRuntimeConfig,
  LLMRuntimeUpdatePayload,
  Profile,
  ProgressState,
  QuizQuestion,
  QuizSubmissionResponse,
  StudyMode,
  SummaryReport,
  ThemeDetailResponse,
  ThemeSummary,
} from "@/types/literary";
import ClassicalStage from "@/components/ClassicalStage";
import CharacterInterviewPanel, {
  type LocalChatItem,
  mapStoredMessagesToChatItems,
} from "@/components/CharacterInterviewPanel";
import RelationshipGraphPanel from "@/components/RelationshipGraphPanel";
import {
  type LocalTutorMessage,
  QuizPanel,
  TutorAndSummaryPanel,
} from "@/components/QuizAndReportPanel";
import SettingsAndGuideModal from "@/components/ThemeAuthoringModal";
import OnboardingBanner from "@/components/OnboardingBanner";

type RightTab = "interview" | "graph" | "quiz" | "tutor";

export default function LiteraryInteractivePage() {
  const [themes, setThemes] = useState<ThemeSummary[]>([]);
  const [selectedThemeId, setSelectedThemeId] = useState<string>("hongmenyan");
  const [themeDetail, setThemeDetail] = useState<ThemeDetailResponse | null>(
    null
  );
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [activeProfileId, setActiveProfileId] =
    useState<string>("guest-default");
  const [progress, setProgress] = useState<ProgressState | null>(null);
  const [summary, setSummary] = useState<SummaryReport | null>(null);
  const [llmMode, setLlmMode] = useState<string>("mock");
  const [llmConfig, setLlmConfig] = useState<LLMRuntimeConfig | null>(null);

  const [rightTab, setRightTab] = useState<RightTab>("interview");
  const [selectedCharacterId, setSelectedCharacterId] =
    useState<string>("xiangyu");
  const [characterChats, setCharacterChats] = useState<
    Record<string, LocalChatItem[]>
  >({});
  const [tutorMessages, setTutorMessages] = useState<LocalTutorMessage[]>([]);
  const [quizSubmissions, setQuizSubmissions] = useState<
    Record<string, QuizSubmissionResponse>
  >({});
  const [focusedQuiz, setFocusedQuiz] = useState<QuizQuestion | null>(null);

  const [highlightedSegmentId, setHighlightedSegmentId] = useState<
    string | null
  >(null);
  const [inspectorEnabled, setInspectorEnabled] = useState<boolean>(false);
  const [settingsModalOpen, setSettingsModalOpen] = useState<boolean>(false);
  const [showOnboarding, setShowOnboarding] = useState<boolean>(true);
  const [profileMenuOpen, setProfileMenuOpen] = useState<boolean>(false);
  const [newNickname, setNewNickname] = useState<string>("");
  const [hasEnteredFinalAct, setHasEnteredFinalAct] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(true);
  const [sendingCharacterId, setSendingCharacterId] = useState<string | null>(
    null
  );
  const [sendingTutor, setSendingTutor] = useState<boolean>(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const profileMenuRef = useRef<HTMLDivElement | null>(null);

  const actsForFinal = themeDetail?.theme.acts ?? [];
  const finalActNumber = actsForFinal.length > 0 ? actsForFinal[actsForFinal.length - 1].act_number : actsForFinal.length;

  const showToast = useCallback((msg: string) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage((curr) => (curr === msg ? null : curr));
    }, 3000);
  }, []);

  useEffect(() => {
    const savedGuide = window.localStorage.getItem("literary_hide_onboarding");
    if (savedGuide === "1") {
      setShowOnboarding(false);
    }
  }, []);

  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (
        profileMenuRef.current &&
        !profileMenuRef.current.contains(e.target as Node)
      ) {
        setProfileMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const loadWorkspace = useCallback(
    async (profileId: string, themeId: string) => {
      setErrorBanner(null);
      const [detail, prog, sum, charHist, tutorHist] = await Promise.all([
        literaryApi.getThemeDetail(themeId),
        literaryApi.getProgress(profileId, themeId),
        literaryApi.getSummaryReport(profileId, themeId),
        literaryApi.getChatHistory(profileId, themeId, "character"),
        literaryApi.getChatHistory(profileId, themeId, "tutor"),
      ]);

      setThemeDetail(detail);
      setProgress(prog);
      setSummary(sum);

      const grouped: Record<string, LocalChatItem[]> = {};
      for (const msg of charHist) {
        const cid = msg.character_id || "unknown";
        const key = `${msg.act_number}:${cid}`;
        if (!grouped[key]) grouped[key] = [];
        grouped[key].push(...mapStoredMessagesToChatItems([msg]));
      }
      setCharacterChats(grouped);

      setTutorMessages(
        tutorHist.map((m) => ({
          id: `tutor-${m.id}`,
          role: m.role,
          content: m.content,
          citedSegments: m.metadata?.cited_segments,
        }))
      );

      const actObj =
        detail.theme.acts.find((a) => a.act_number === prog.current_act) ??
        detail.theme.acts[0];
      if (actObj && actObj.active_character_ids.length > 0) {
        setSelectedCharacterId((prev) =>
          actObj.active_character_ids.includes(prev)
            ? prev
            : actObj.active_character_ids[0]
        );
      }
    },
    []
  );

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      try {
        setLoading(true);
        const [health, llmSettings, themeList, profileList] = await Promise.all([
          literaryApi.health(),
          literaryApi.getLLMSettings(),
          literaryApi.listThemes(),
          literaryApi.listProfiles(),
        ]);
        if (cancelled) return;
        setLlmMode(health.llm_mode);
        setLlmConfig(llmSettings);
        setThemes(themeList);
        setProfiles(profileList);
        const initialTheme = themeList[0]?.theme_id ?? "hongmenyan";
        const initialProfile = profileList[0]?.id ?? "guest-default";
        setSelectedThemeId(initialTheme);
        setActiveProfileId(initialProfile);
        await loadWorkspace(initialProfile, initialTheme);
      } catch {
        if (!cancelled) {
          setErrorBanner("目前無法連線至學習伺服器，請確認後端服務已啟動。");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    boot();
    return () => {
      cancelled = true;
    };
  }, [loadWorkspace]);

  const currentActObj = useMemo(() => {
    if (!themeDetail || !progress) return null;
    return (
      themeDetail.theme.acts.find(
        (a) => a.act_number === progress.current_act
      ) ?? themeDetail.theme.acts[0]
    );
  }, [themeDetail, progress]);

  const activeProfile = useMemo(
    () => profiles.find((p) => p.id === activeProfileId) ?? null,
    [profiles, activeProfileId]
  );

  const handleDismissOnboarding = () => {
    setShowOnboarding(false);
    window.localStorage.setItem("literary_hide_onboarding", "1");
  };

  const handleReopenGuide = () => {
    setShowOnboarding(true);
    window.localStorage.removeItem("literary_hide_onboarding");
  };

  const handleSaveLLMConfig = async (payload: LLMRuntimeUpdatePayload) => {
    const updated = await literaryApi.updateLLMSettings(payload);
    setLlmConfig(updated);
    setLlmMode(updated.llm_mode);
    const label =
      updated.llm_profile === "ollama"
        ? `本機 Ollama (${updated.active_model})`
        : updated.llm_profile === "uedu"
        ? `學校 Uedu API (${updated.active_model})`
        : "離線模擬模式 (mock)";
    showToast(`已切換 AI 引擎至「${label}」`);
  };

  const handleSelectProfile = async (pid: string) => {
    setActiveProfileId(pid);
    setProfileMenuOpen(false);
    setQuizSubmissions({});
    setFocusedQuiz(null);
    setHasEnteredFinalAct(false);
    await loadWorkspace(pid, selectedThemeId);
  };

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newNickname.trim();
    if (!trimmed) return;
    try {
      const created = await literaryApi.createProfile(trimmed);
      setProfiles((prev) => [...prev, created]);
      setNewNickname("");
      setProfileMenuOpen(false);
      await handleSelectProfile(created.id);
      showToast(`已建立並切換至「${created.nickname}」`);
    } catch {
      setErrorBanner("建立學生存檔失敗，請稍後再試。");
    }
  };

  const handleModeSwitch = async (mode: StudyMode) => {
    if (!activeProfile) return;
    try {
      const updated = await literaryApi.updateProfileMode(
        activeProfile.id,
        mode
      );
      setProfiles((prev) =>
        prev.map((p) => (p.id === updated.id ? updated : p))
      );
      const prog = await literaryApi.getProgress(
        activeProfile.id,
        selectedThemeId
      );
      setProgress(prog);
      showToast(
        mode === "quest"
          ? "已切換至「闖關學習模式」"
          : "已切換至「自由閱讀模式」"
      );
    } catch {
      setErrorBanner("切換學習模式失敗，請重試。");
    }
  };

  const handleResetProgress = async () => {
    try {
      setProfileMenuOpen(false);
      await literaryApi.resetProfile(activeProfileId, selectedThemeId);
      setQuizSubmissions({});
      setFocusedQuiz(null);
      setHasEnteredFinalAct(false);
      await loadWorkspace(activeProfileId, selectedThemeId);
      showToast("已將本篇學習進度重置回第一幕");
    } catch {
      setErrorBanner("重置進度失敗，請稍後再試。");
    }
  };

  const handleSelectAct = async (targetAct: number) => {
    try {
      setErrorBanner(null);
      const prog = await literaryApi.advanceAct({
        profile_id: activeProfileId,
        theme_id: selectedThemeId,
        target_act: targetAct,
      });
      setProgress(prog);
      setFocusedQuiz(null);
      if (targetAct === finalActNumber) setHasEnteredFinalAct(true);
      const actObj = themeDetail?.theme.acts.find(
        (a) => a.act_number === targetAct
      );
      if (actObj && actObj.active_character_ids.length > 0) {
        setSelectedCharacterId((prev) =>
          actObj.active_character_ids.includes(prev)
            ? prev
            : actObj.active_character_ids[0]
        );
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "無法切換至該幕");
    }
  };

  const handleSendCharacterMessage = async (
    message: string,
    characterId?: string
  ) => {
    if (!currentActObj) return;
    const charId = characterId ?? selectedCharacterId;
    const chatKey = `${currentActObj.act_number}:${charId}`;
    const userItem: LocalChatItem = {
      id: `local-u-${Date.now()}`,
      role: "user",
      content: message,
    };
    setCharacterChats((prev) => ({
      ...prev,
      [chatKey]: [...(prev[chatKey] ?? []), userItem],
    }));

    setSendingCharacterId(charId);
    setErrorBanner(null);
    try {
      const res = await literaryApi.chatWithCharacter({
        profile_id: activeProfileId,
        theme_id: selectedThemeId,
        act_number: currentActObj.act_number,
        character_id: charId,
        message,
      });
      const assistantItem: LocalChatItem = {
        id: `local-a-${Date.now()}`,
        role: "assistant",
        content: res.reply,
        citedSegments: res.cited_segments,
        auditTrace: res.audit_trace,
      };
      setCharacterChats((prev) => ({
        ...prev,
        [chatKey]: [...(prev[chatKey] ?? []), assistantItem],
      }));

      const updatedProg = await literaryApi.getProgress(
        activeProfileId,
        selectedThemeId
      );
      setProgress(updatedProg);
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err);
      setErrorBanner(`發送問題失敗，請再試一次。（${detail}）`);
    } finally {
      setSendingCharacterId(null);
    }
  };

  const handleSubmitQuiz = async (quizId: string, selectedIds: string[]) => {
    const res = await literaryApi.submitQuiz({
      profile_id: activeProfileId,
      theme_id: selectedThemeId,
      quiz_id: quizId,
      selected_option_ids: selectedIds,
    });
    setQuizSubmissions((prev) => ({ ...prev, [quizId]: res }));
    const [prog, sum] = await Promise.all([
      literaryApi.getProgress(activeProfileId, selectedThemeId),
      literaryApi.getSummaryReport(activeProfileId, selectedThemeId),
    ]);
    setProgress(prog);
    setSummary(sum);
    return res;
  };

  const handleSendTutor = async (question: string, quizId?: string) => {
    if (!currentActObj) return;
    const userMsg: LocalTutorMessage = {
      id: `tu-u-${Date.now()}`,
      role: "user",
      content: question,
    };
    setTutorMessages((prev) => [...prev, userMsg]);
    setSendingTutor(true);
    setErrorBanner(null);
    try {
      const res = await literaryApi.chatWithTutor({
        profile_id: activeProfileId,
        theme_id: selectedThemeId,
        act_number: currentActObj.act_number,
        question,
        quiz_id: quizId,
      });
      setTutorMessages((prev) => [
        ...prev,
        {
          id: `tu-a-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          citedSegments: res.cited_segments,
        },
      ]);
    } catch {
      setErrorBanner("國文導師暫時無法回覆，請稍後重試。");
    } finally {
      setSendingTutor(false);
    }
  };

  const handleAskTutorAboutQuiz = async (quiz: QuizQuestion) => {
    setFocusedQuiz(quiz);
    setRightTab("tutor");
    await handleSendTutor(
      `請老師解析這題的考點與常見誤區：${quiz.prompt}`,
      quiz.id
    );
  };

  const handleCiteClick = async (segmentId: string, actNumber: number) => {
    if (progress && actNumber !== progress.current_act) {
      if (
        progress.study_mode === "free" ||
        actNumber <= progress.highest_unlocked_act
      ) {
        await handleSelectAct(actNumber);
      }
    }
    setHighlightedSegmentId(segmentId);
    setTimeout(() => {
      const el = document.getElementById(`segment-${segmentId}`);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 100);
    setTimeout(() => {
      setHighlightedSegmentId((curr) => (curr === segmentId ? null : curr));
    }, 4000);
  };

  if (loading || !themeDetail || !progress || !currentActObj) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 text-center">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#d9cbb2] border-t-[#991b1b]" />
        <p className="font-classical text-lg font-semibold text-[#4a3f30]">
          正在展開書卷，請稍候……
        </p>
        {errorBanner && (
          <p className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-xs text-rose-800">
            {errorBanner}
          </p>
        )}
      </div>
    );
  }

  const theme = themeDetail.theme;
  const currentGraph =
    themeDetail.visible_graphs_by_act[String(currentActObj.act_number)] ?? null;
  const questCompleted = progress.completed_quest_acts.includes(
    currentActObj.act_number
  );
  const quizUnlocked = progress.completed_quest_acts.includes(finalActNumber) || (progress.study_mode === "free" && (hasEnteredFinalAct || progress.highest_unlocked_act >= finalActNumber));
  const quizPassed = progress.passed_quiz_acts.includes(
    currentActObj.act_number
  );
  const offTargetTurns =
    progress.off_target_turns_by_act[String(currentActObj.act_number)] ?? 0;

  return (
    <div className="min-h-screen pb-8 lg:flex lg:h-screen lg:flex-col lg:overflow-hidden lg:pb-0">
      {/* Clean Single-Row Production Header */}
      <header className="sticky top-0 z-30 shrink-0 border-b border-[#dfd2b9] bg-[#fffdf9]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          {/* Brand + Theme Selector */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#991b1b] text-white shadow-xs">
                <ScrollText className="h-5 w-5" />
              </div>
              <div>
                <h1 className="font-classical text-base font-bold tracking-wide text-[#1f1b16] sm:text-lg">
                  典籍智境
                </h1>
                <p className="text-[11px] text-[#6d5f4c]">
                  {theme.source_work} · {theme.author}
                </p>
              </div>
            </div>

            <div className="h-6 w-px bg-[#e4d8c1] hidden sm:block" />

            <select
              aria-label="選擇文學主題"
              value={selectedThemeId}
              onChange={async (e) => {
                const nextId = e.target.value;
                setSelectedThemeId(nextId);
                setQuizSubmissions({});
                setFocusedQuiz(null);
                setHasEnteredFinalAct(false);
                await loadWorkspace(activeProfileId, nextId);
              }}
              className="rounded-xl border border-[#d6c7aa] bg-[#fbf7ee] px-3 py-1.5 text-xs font-bold text-[#1f1b16] focus:border-[#991b1b] focus:outline-none"
            >
              {themes.map((t) => (
                <option key={t.theme_id} value={t.theme_id}>
                  《{t.title}》（{t.act_count} 幕）
                </option>
              ))}
            </select>
          </div>

          {/* Center Study Mode Segmented Switch */}
          <div className="flex rounded-xl border border-[#d6c7aa] bg-[#f4ecdc] p-0.5 text-xs">
            <button
              type="button"
              title="每幕先完成角色探索與學測小檢核，依序解鎖下一幕"
              onClick={() => handleModeSwitch("quest")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-semibold transition ${
                progress.study_mode === "quest"
                  ? "bg-[#991b1b] text-white shadow-xs"
                  : "text-[#5c5346] hover:text-[#1f1b16]"
              }`}
            >
              <Target className="h-3.5 w-3.5" />
              闖關學習
            </button>
            <button
              type="button"
              title="無障礙瀏覽全五幕與訪談所有人物，隨時作答總測驗"
              onClick={() => handleModeSwitch("free")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-semibold transition ${
                progress.study_mode === "free"
                  ? "bg-teal-800 text-white shadow-xs"
                  : "text-[#5c5346] hover:text-[#1f1b16]"
              }`}
            >
              <Compass className="h-3.5 w-3.5" />
              自由閱讀
            </button>
          </div>

          {/* Right Utilities: Guide button, Profile Dropdown, Settings Gear */}
          <div className="flex items-center gap-2">
            {!showOnboarding && (
              <button
                type="button"
                onClick={handleReopenGuide}
                className="inline-flex items-center gap-1 rounded-xl border border-[#d6c7aa] bg-white px-2.5 py-1.5 text-xs font-medium text-[#4a3f30] transition hover:bg-[#f6efe0]"
              >
                <BookOpen className="h-3.5 w-3.5 text-[#991b1b]" />
                <span className="hidden sm:inline">導讀</span>
              </button>
            )}

            {/* Profile Popover Menu */}
            <div className="relative" ref={profileMenuRef}>
              <button
                type="button"
                onClick={() => setProfileMenuOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#d6c7aa] bg-white px-3 py-1.5 text-xs font-semibold text-[#1f1b16] transition hover:bg-[#f6efe0]"
              >
                <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-[#991b1b] text-[10px] font-bold text-white">
                  {activeProfile?.nickname.slice(0, 1) ?? "學"}
                </span>
                <span className="max-w-[110px] truncate">
                  {activeProfile?.nickname ?? "學生"}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[#756550]" />
              </button>

              {profileMenuOpen && (
                <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] p-3 shadow-xl z-40">
                  <div className="mb-1.5 text-[11px] font-bold text-[#6d5f4c]">
                    切換學習存檔（自動保存進度）
                  </div>
                  <div className="max-h-36 space-y-1 overflow-y-auto">
                    {profiles.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => handleSelectProfile(p.id)}
                        className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                          p.id === activeProfileId
                            ? "bg-[#fef2f2] font-bold text-[#991b1b]"
                            : "text-[#3e3427] hover:bg-[#f6efe0]"
                        }`}
                      >
                        <span className="truncate">{p.nickname}</span>
                        {p.id === activeProfileId && (
                          <Check className="h-3.5 w-3.5 shrink-0" />
                        )}
                      </button>
                    ))}
                  </div>

                  <form
                    onSubmit={handleCreateProfile}
                    className="mt-2.5 flex gap-1.5 border-t border-[#ece1cc] pt-2.5"
                  >
                    <input
                      type="text"
                      value={newNickname}
                      onChange={(e) => setNewNickname(e.target.value)}
                      placeholder="新學生暱稱..."
                      className="min-w-0 flex-1 rounded-lg border border-[#d6c7aa] bg-white px-2 py-1 text-xs focus:border-[#991b1b] focus:outline-none"
                    />
                    <button
                      type="submit"
                      title="建立並切換"
                      className="inline-flex items-center gap-1 rounded-lg bg-[#991b1b] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#7f1d1d]"
                    >
                      <UserPlus className="h-3 w-3" />
                      新增
                    </button>
                  </form>

                  <button
                    type="button"
                    onClick={handleResetProgress}
                    className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50/70 px-2.5 py-1.5 text-xs font-semibold text-rose-800 transition hover:bg-rose-100"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    重置此存檔的《{theme.title}》進度
                  </button>
                </div>
              )}
            </div>

            {/* Settings, LLM Switcher & Inspector Gear */}
            <button
              type="button"
              onClick={() => setSettingsModalOpen(true)}
              title="切換 AI 模型引擎、系統設定與 AI 稽核開關"
              className={`relative inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-medium transition ${
                inspectorEnabled
                  ? "border-indigo-400 bg-indigo-50 text-indigo-900"
                  : "border-[#d6c7aa] bg-white text-[#4a3f30] hover:bg-[#f6efe0]"
              }`}
            >
              <Cpu className="h-3.5 w-3.5 text-[#991b1b]" />
              <span className="hidden md:inline max-w-[110px] truncate font-semibold">
                {llmConfig?.llm_profile === "ollama"
                  ? `Ollama · ${llmConfig.active_model}`
                  : llmConfig?.llm_profile === "uedu"
                  ? `Uedu · ${llmConfig.active_model}`
                  : "Mock 模擬"}
              </span>
              <Settings className="h-4 w-4" />
              {inspectorEnabled && (
                <span className="h-2 w-2 rounded-full bg-indigo-600" />
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Subtle Floating Toast */}
      {toastMessage && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl border border-[#dfd2b9] bg-[#1f1b16] px-4 py-2.5 text-xs font-semibold text-white shadow-lg">
          {toastMessage}
        </div>
      )}

      <main className="mx-auto w-full max-w-[1440px] px-4 pt-3 sm:px-6 lg:flex lg:min-h-0 lg:flex-1 lg:flex-col lg:overflow-hidden lg:pb-3">
        {errorBanner && (
          <div className="mb-3 shrink-0 flex items-center justify-between rounded-xl border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-medium text-rose-900">
            <span>⚠️ {errorBanner}</span>
            <button
              type="button"
              onClick={() => setErrorBanner(null)}
              className="underline"
            >
              關閉
            </button>
          </div>
        )}

        {/* Main Two-Column Workbench (One-Page Right Workspace on Desktop) */}
        <div className="grid grid-cols-1 items-start gap-4 lg:min-h-0 lg:flex-1 lg:grid-cols-12 lg:items-stretch">
          {/* Left: Story Background + Compact Act Stepper + Canonical Text Stage (Independently Scrollable on Desktop) */}
          <div className="flex flex-col gap-3 lg:col-span-7 lg:min-h-0 lg:overflow-y-auto lg:pr-1">
            {showOnboarding ? (
              <OnboardingBanner
                title={theme.title}
                era={theme.era}
                summary={theme.summary}
                studyMode={progress.study_mode}
                onDismiss={handleDismissOnboarding}
              />
            ) : (
              <button
                type="button"
                onClick={handleReopenGuide}
                className="flex shrink-0 items-center justify-between rounded-xl border border-[#dfd2b9] bg-[#fbf5e8] px-3.5 py-2 text-left text-xs font-medium text-[#4a3f30] transition hover:border-[#b9a585] hover:bg-[#fffdf9]"
              >
                <span className="inline-flex items-center gap-1.5 font-semibold text-[#991b1b]">
                  <BookOpen className="h-3.5 w-3.5" />
                  《{theme.title}》跨時空研讀導覽 · {theme.era}
                </span>
                <span className="inline-flex items-center gap-1 text-[11px] text-[#756550]">
                  <ChevronDown className="h-3.5 w-3.5" />
                  展開背景與導覽
                </span>
              </button>
            )}

            {/* Compact 5-Act Stepper matching left column width */}
            <div className="shrink-0 rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] px-3 py-2.5 shadow-xs">
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-5">
                {theme.acts.map((a) => {
                  const isCurrent = a.act_number === currentActObj.act_number;
                  const isLocked =
                    progress.study_mode === "quest" &&
                    a.act_number > progress.highest_unlocked_act;
                  const isDone =
                    progress.study_mode === "quest"
                      ? progress.passed_quiz_acts.includes(a.act_number)
                      : a.act_number < currentActObj.act_number;
                  const shortTitle = a.title.replace(/^第.+?幕｜/, "");

                  return (
                    <button
                      key={a.act_number}
                      type="button"
                      disabled={isLocked}
                      title={a.title}
                      onClick={() => handleSelectAct(a.act_number)}
                      className={`group flex items-center gap-1.5 rounded-xl border px-2 py-1.5 text-left transition ${
                        isCurrent
                          ? "border-[#991b1b] bg-[#fef2f2]/90 shadow-xs ring-1 ring-[#991b1b]/20"
                          : isLocked
                          ? "cursor-not-allowed border-[#ebe0cb] bg-stone-100/70 opacity-60"
                          : "border-[#e6dac3] bg-[#fbf7ee] hover:border-[#b9a585] hover:bg-white"
                      }`}
                    >
                      <span
                        className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                          isCurrent
                            ? "bg-[#991b1b] text-white"
                            : isDone
                            ? "bg-teal-700 text-white"
                            : isLocked
                            ? "bg-stone-300 text-stone-600"
                            : "bg-[#e7dcc7] text-[#4a3f30]"
                        }`}
                      >
                        {isLocked ? (
                          <Lock className="h-2.5 w-2.5" />
                        ) : isDone ? (
                          <Check className="h-3 w-3" />
                        ) : (
                          a.act_number
                        )}
                      </span>
                      <div className="min-w-0">
                        <div
                          className={`text-[10px] font-bold leading-tight ${
                            isCurrent ? "text-[#991b1b]" : "text-[#756550]"
                          }`}
                        >
                          第{a.act_number}幕
                        </div>
                        <div className="truncate text-[11px] font-semibold leading-tight text-[#1f1b16]">
                          {shortTitle}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <ClassicalStage
              act={currentActObj}
              totalActs={theme.acts.length}
              studyMode={progress.study_mode}
              highestUnlockedAct={progress.highest_unlocked_act}
              highlightedSegmentId={highlightedSegmentId}
              questCompleted={questCompleted}
              quizPassed={quizPassed}
              onSelectAct={handleSelectAct}
            />
          </div>

          {/* Right: Full-Height Multi-Tab Interactive Workspace */}
          <div className="lg:col-span-5 lg:flex lg:min-h-0 lg:flex-col">
            <div className="flex flex-col rounded-2xl border border-[#dfd2b9] bg-[#fffdf9] shadow-sm lg:h-full lg:min-h-0">
              <div className="shrink-0 grid grid-cols-4 border-b border-[#e9dec8] bg-[#f7f1e3] p-1.5 rounded-t-2xl text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setRightTab("interview")}
                  className={`flex items-center justify-center gap-1 rounded-xl py-2 transition ${
                    rightTab === "interview"
                      ? "bg-white text-[#991b1b] shadow-xs"
                      : "text-[#5c5346] hover:text-[#1f1b16]"
                  }`}
                >
                  <MessageSquare className="h-3.5 w-3.5" />
                  <span className="truncate">角色訪談</span>
                </button>

                <button
                  type="button"
                  onClick={() => setRightTab("graph")}
                  className={`flex items-center justify-center gap-1 rounded-xl py-2 transition ${
                    rightTab === "graph"
                      ? "bg-white text-[#991b1b] shadow-xs"
                      : "text-[#5c5346] hover:text-[#1f1b16]"
                  }`}
                >
                  <Network className="h-3.5 w-3.5" />
                  <span className="truncate">關係圖譜</span>
                </button>

                <button
                  type="button"
                  onClick={() => setRightTab("quiz")}
                  className={`flex items-center justify-center gap-1 rounded-xl py-2 transition ${
                    rightTab === "quiz"
                      ? "bg-white text-[#991b1b] shadow-xs"
                      : "text-[#5c5346] hover:text-[#1f1b16]"
                  }`}
                >
                  <BookOpenCheck className="h-3.5 w-3.5" />
                  <span className="truncate">學測檢核</span>
                </button>

                <button
                  type="button"
                  onClick={() => setRightTab("tutor")}
                  className={`flex items-center justify-center gap-1 rounded-xl py-2 transition ${
                    rightTab === "tutor"
                      ? "bg-white text-teal-800 shadow-xs"
                      : "text-[#5c5346] hover:text-[#1f1b16]"
                  }`}
                >
                  <GraduationCap className="h-3.5 w-3.5" />
                  <span className="truncate">導師診斷</span>
                </button>
              </div>

              <div
                className={`p-3 lg:min-h-0 lg:flex-1 ${
                  rightTab === "interview"
                    ? "lg:flex lg:flex-col lg:overflow-hidden"
                    : "lg:overflow-y-auto"
                }`}
              >
                {rightTab === "interview" && (
                  <CharacterInterviewPanel
                    act={currentActObj}
                    allCharacters={theme.characters}
                    studyMode={progress.study_mode}
                    selectedCharacterId={selectedCharacterId}
                    onSelectCharacter={setSelectedCharacterId}
                    messages={
                      characterChats[
                        `${currentActObj.act_number}:${selectedCharacterId}`
                      ] ?? []
                    }
                    questCompleted={questCompleted}
                    offTargetTurns={offTargetTurns}
                    inspectorEnabled={inspectorEnabled}
                    sending={sendingCharacterId !== null}
                    sendingCharacterId={sendingCharacterId}
                    onSendMessage={handleSendCharacterMessage}
                    onCiteClick={handleCiteClick}
                  />
                )}

                {rightTab === "graph" && (
                  <RelationshipGraphPanel
                    actNumber={currentActObj.act_number}
                    graph={currentGraph}
                    hasKnowledgeGraph={Boolean(
                      theme.knowledge_graph?.relations?.length
                    )}
                  />
                )}

                {rightTab === "quiz" && (
                  <QuizPanel
                    act={currentActObj}
                    allActs={theme.acts}
                    finalQuizzes={theme.final_quizzes}
                    studyMode={progress.study_mode}
                    quizUnlocked={quizUnlocked}
                    quizPassedForCurrentAct={quizPassed}
                    quizResults={progress.quiz_results}
                    quizAttempts={progress.quiz_attempts}
                    submissions={quizSubmissions}
                    onSubmitQuiz={handleSubmitQuiz}
                    onCiteClick={handleCiteClick}
                    onAskTutorAboutQuiz={handleAskTutorAboutQuiz}
                    onAdvanceAct={handleSelectAct}
                    onJumpToReport={() => setRightTab("tutor")}
                  />
                )}

                {rightTab === "tutor" && (
                  <TutorAndSummaryPanel
                    act={currentActObj}
                    summary={summary}
                    tutorMessages={tutorMessages}
                    focusedQuiz={focusedQuiz}
                    sending={sendingTutor}
                    onSendTutor={handleSendTutor}
                    onCiteClick={handleCiteClick}
                    onJumpToAct={handleSelectAct}
                  />
                )}
              </div>
            </div>
          </div>
        </div>
      </main>

      <SettingsAndGuideModal
        open={settingsModalOpen}
        onClose={() => setSettingsModalOpen(false)}
        llmMode={llmMode}
        llmConfig={llmConfig}
        onSaveLLMConfig={handleSaveLLMConfig}
        inspectorEnabled={inspectorEnabled}
        onToggleInspector={() => setInspectorEnabled((v) => !v)}
        onReopenGuide={handleReopenGuide}
      />
    </div>
  );
}
