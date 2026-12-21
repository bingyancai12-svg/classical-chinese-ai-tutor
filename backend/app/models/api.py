"""API request and response schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

from app.models.theme import (
    CharacterProfile,
    GSATDimension,
    RelationEdge,
    TextSegment,
    ThemePack,
)


StudyMode = Literal["quest", "free"]


class ThemeSummary(BaseModel):
    theme_id: str
    title: str
    source_work: str
    author: str
    era: str
    summary: str
    act_count: int
    character_count: int
    has_knowledge_graph: bool


class ProfileCreate(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=40)


class ProfileModeUpdate(BaseModel):
    study_mode: StudyMode


class ProfileOut(BaseModel):
    id: str
    nickname: str
    study_mode: StudyMode
    created_at: str


class EpistemicFilterTrace(BaseModel):
    act_number: int
    character_id: str
    visible_segment_ids: list[str]
    retrieved_segment_ids: list[str]
    retrieval_strategy: str
    visible_relation_count: int
    blocked_spoiler_facts: list[str]


class GuardrailAuditTrace(BaseModel):
    llm_mode: str
    programmatic_citation_check: Literal["PASS", "FILTERED_INVALID_IDS", "AUTO_ATTACHED"]
    invalid_cited_ids_removed: list[str] = Field(default_factory=list)
    spoiler_guardrail_status: Literal["PASS", "RETRIED_AND_FIXED", "BLOCKED_FALLBACK"]
    retry_count: int = 0
    guardrail_reason: str = ""
    epistemic_filter: EpistemicFilterTrace


class CitedSegmentOut(BaseModel):
    id: str
    classical_text: str
    modern_translation: str
    act_number: int


class CharacterChatRequest(BaseModel):
    profile_id: str
    theme_id: str
    act_number: int = Field(..., ge=1)
    character_id: str
    message: str = Field(..., min_length=1, max_length=600)


class CharacterChatResponse(BaseModel):
    character_id: str
    character_name: str
    badge: str = "💬 AI 角色演繹"
    reply: str
    cited_segments: list[CitedSegmentOut]
    quest_completed: bool
    off_target_turns: int
    should_show_hint: bool
    hint_text: str | None = None
    audit_trace: GuardrailAuditTrace


class TutorChatRequest(BaseModel):
    profile_id: str
    theme_id: str
    act_number: int = Field(..., ge=1)
    question: str = Field(..., min_length=1, max_length=600)
    quiz_id: str | None = None


class TutorChatResponse(BaseModel):
    badge: str = "🎓 AI 國文導師"
    reply: str
    cited_segments: list[CitedSegmentOut]
    audit_note: str


class QuizSubmissionRequest(BaseModel):
    profile_id: str
    theme_id: str
    quiz_id: str
    selected_option_ids: list[str] = Field(..., min_length=1)


class QuizSubmissionResponse(BaseModel):
    quiz_id: str
    is_correct: bool
    attempts: int
    answer_revealed: bool
    correct_option_ids: list[str] | None = None
    explanation: str | None = None
    dimension: GSATDimension
    related_segments: list[CitedSegmentOut]


class ActAdvanceRequest(BaseModel):
    profile_id: str
    theme_id: str
    target_act: int = Field(..., ge=1)


class ProgressStateOut(BaseModel):
    profile_id: str
    theme_id: str
    study_mode: StudyMode
    current_act: int
    highest_unlocked_act: int
    completed_quest_acts: list[int]
    passed_quiz_acts: list[int]
    off_target_turns_by_act: dict[int, int]
    quiz_results: dict[str, bool]
    quiz_attempts: dict[str, int]


class CharacterDialogueRecord(BaseModel):
    act_number: int
    character_id: str | None = None
    character_name: str | None = None
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class SummaryReportOut(BaseModel):
    profile_id: str
    theme_id: str
    study_mode: StudyMode
    total_acts: int
    completed_acts: int
    total_quizzes: int
    attempted_quizzes: int
    correct_quizzes: int
    first_try_correct_quizzes: int
    character_dialogues: list[CharacterDialogueRecord]


class VisibleKnowledgeGraphOut(BaseModel):
    act_number: int
    nodes: list[CharacterProfile]
    edges: list[RelationEdge]


class LLMCallTraceOut(BaseModel):
    stage: str
    model: str
    system_prompt: str
    user_prompt: str
    raw_response: str
    cleaned_response: str
    cleaned_diff: bool = False


class LLMAuditLogOut(BaseModel):
    id: int
    profile_id: str
    theme_id: str
    act_number: int
    channel: str
    character_id: str | None = None
    provider_mode: str
    model: str
    calls: list[LLMCallTraceOut] = Field(default_factory=list)
    triggered_rules: list[str] = Field(default_factory=list)
    raw_reply: str = ""
    cleaned_reply: str = ""
    created_at: str


class ThemeDetailOut(BaseModel):
    theme: ThemePack
    visible_graphs_by_act: dict[int, VisibleKnowledgeGraphOut]


LLMProfile = Literal["mock", "ollama", "uedu"]


class LLMRuntimeConfigOut(BaseModel):
    llm_profile: LLMProfile
    llm_mode: Literal["mock", "live"]
    active_base_url: str
    active_model: str
    ollama_base_url: str
    ollama_model: str
    uedu_base_url: str
    uedu_model: str
    has_uedu_api_key: bool
    uedu_key_source: Literal["env", "runtime", "none"]


class LLMRuntimeUpdateRequest(BaseModel):
    llm_profile: LLMProfile
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    uedu_base_url: str | None = None
    uedu_model: str | None = None
    uedu_api_key: str | None = None


class OllamaModelsOut(BaseModel):
    reachable: bool
    base_url: str
    models: list[str] = Field(default_factory=list)
    error: str | None = None
