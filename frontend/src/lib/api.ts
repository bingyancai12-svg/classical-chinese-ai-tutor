import type {
  CharacterChatResponse,
  LLMAuditLog,
  LLMRuntimeConfig,
  LLMRuntimeUpdatePayload,
  OllamaModelsResponse,
  Profile,
  ProgressState,
  QuizSubmissionResponse,
  StoredChatMessage,
  StudyMode,
  SummaryReport,
  ThemeDetailResponse,
  ThemeSummary,
  TutorChatResponse,
} from "@/types/literary";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const payload = await res.json();
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const literaryApi = {
  health: () =>
    apiFetch<{
      status: string;
      llm_mode: string;
      llm_profile?: string;
      active_model?: string;
      themes_loaded: number;
    }>("/api/health"),
  getLLMSettings: () => apiFetch<LLMRuntimeConfig>("/api/settings/llm"),
  updateLLMSettings: (payload: LLMRuntimeUpdatePayload) =>
    apiFetch<LLMRuntimeConfig>("/api/settings/llm", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  discoverOllamaModels: (baseUrl?: string) =>
    apiFetch<OllamaModelsResponse>(
      `/api/settings/ollama/models${
        baseUrl ? `?base_url=${encodeURIComponent(baseUrl)}` : ""
      }`
    ),
  listThemes: () => apiFetch<ThemeSummary[]>("/api/themes"),
  getThemeDetail: (themeId: string) =>
    apiFetch<ThemeDetailResponse>(`/api/themes/${encodeURIComponent(themeId)}`),
  listProfiles: () => apiFetch<Profile[]>("/api/profiles"),
  createProfile: (nickname: string) =>
    apiFetch<Profile>("/api/profiles", {
      method: "POST",
      body: JSON.stringify({ nickname }),
    }),
  updateProfileMode: (profileId: string, studyMode: StudyMode) =>
    apiFetch<Profile>(`/api/profiles/${encodeURIComponent(profileId)}/mode`, {
      method: "PATCH",
      body: JSON.stringify({ study_mode: studyMode }),
    }),
  resetProfile: (profileId: string, themeId?: string) =>
    apiFetch<{ reset: boolean }>(
      `/api/profiles/${encodeURIComponent(profileId)}/reset${
        themeId ? `?theme_id=${encodeURIComponent(themeId)}` : ""
      }`,
      { method: "POST" }
    ),
  getProgress: (profileId: string, themeId: string) =>
    apiFetch<ProgressState>(
      `/api/progress/${encodeURIComponent(profileId)}/${encodeURIComponent(
        themeId
      )}`
    ),
  getChatHistory: (
    profileId: string,
    themeId: string,
    channel?: string,
    characterId?: string
  ) => {
    const params = new URLSearchParams();
    if (channel) params.set("channel", channel);
    if (characterId) params.set("character_id", characterId);
    const qs = params.toString();
    return apiFetch<StoredChatMessage[]>(
      `/api/chat/history/${encodeURIComponent(profileId)}/${encodeURIComponent(
        themeId
      )}${qs ? `?${qs}` : ""}`
    );
  },
  chatWithCharacter: (payload: {
    profile_id: string;
    theme_id: string;
    act_number: number;
    character_id: string;
    message: string;
  }) =>
    apiFetch<CharacterChatResponse>("/api/chat/character", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  chatWithTutor: (payload: {
    profile_id: string;
    theme_id: string;
    act_number: number;
    question: string;
    quiz_id?: string;
  }) =>
    apiFetch<TutorChatResponse>("/api/chat/tutor", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitQuiz: (payload: {
    profile_id: string;
    theme_id: string;
    quiz_id: string;
    selected_option_ids: string[];
  }) =>
    apiFetch<QuizSubmissionResponse>("/api/quiz/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  advanceAct: (payload: {
    profile_id: string;
    theme_id: string;
    target_act: number;
  }) =>
    apiFetch<ProgressState>("/api/acts/advance", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getSummaryReport: (profileId: string, themeId: string) =>
    apiFetch<SummaryReport>(
      `/api/summary/${encodeURIComponent(profileId)}/${encodeURIComponent(
        themeId
      )}`
    ),
  getTeacherLogs: (params?: {
    profile_id?: string;
    theme_id?: string;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.profile_id) qs.set("profile_id", params.profile_id);
    if (params?.theme_id) qs.set("theme_id", params.theme_id);
    if (params?.limit) qs.set("limit", String(params.limit));
    const query = qs.toString();
    return apiFetch<LLMAuditLog[]>(
      `/api/teacher/logs${query ? `?${query}` : ""}`
    );
  },
};
