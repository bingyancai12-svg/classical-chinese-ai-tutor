export type StudyMode = "quest" | "free";

export type AnnotationCategory =
  | "一詞多義"
  | "詞類活用"
  | "成語典故"
  | "重要詞義"
  | "人物性格與敘事筆法";

export type GSATDimension =
  | "字詞活用與一詞多義"
  | "成語典故與修辭"
  | "人物性格與敘事筆法"
  | "情節因果與文意推論";

export interface VocabAnnotation {
  term: string;
  reading: string | null;
  category: AnnotationCategory;
  explanation: string;
  exam_tip: string;
}

export interface SourcedCommentary {
  content: string;
  source: string;
}

export interface TextSegment {
  id: string;
  speaker: string;
  classical_text: string;
  modern_translation: string;
  annotations: VocabAnnotation[];
  commentary: SourcedCommentary | null;
}

export interface SuggestedQuestion {
  character_id: string;
  label: string;
  question: string;
}

export interface ExplorationQuest {
  title: string;
  description: string;
  target_character_ids: string[];
  completion_criteria: string;
  key_concepts: string[];
  suggested_questions: SuggestedQuestion[];
  hint: string;
}

export interface QuizOption {
  id: string;
  text: string;
}

export interface QuizQuestion {
  id: string;
  scope: "act" | "final_synthesis";
  dimension: GSATDimension;
  question_type: "single" | "multiple";
  prompt: string;
  options: QuizOption[];
  correct_option_ids: string[];
  explanation: string;
  related_segment_ids: string[];
}

export interface Act {
  act_number: number;
  title: string;
  setting: string;
  summary: string;
  active_character_ids: string[];
  segments: TextSegment[];
  act_commentary: SourcedCommentary | null;
  exploration_quest: ExplorationQuest;
  quizzes: QuizQuestion[];
}

export interface CharacterProfile {
  id: string;
  name: string;
  courtesy_or_title: string;
  camp: string;
  personality: string;
  speaking_style: string;
  first_person_pronouns?: string[];
  core_motivation: string;
  avatar_color: string;
}

export interface RelationEdge {
  id: string;
  source_id: string;
  target_id: string;
  label: string;
  relation_type: "ally" | "rival" | "secret" | "counsel" | "kinship";
  appear_act: number;
  visible_to_character_ids: string[];
  note: string;
}

export interface ThemePack {
  schema_version: string;
  theme_id: string;
  title: string;
  source_work: string;
  author: string;
  era: string;
  summary: string;
  gsat_focus: string[];
  characters: CharacterProfile[];
  acts: Act[];
  final_quizzes: QuizQuestion[];
  knowledge_graph: {
    relations: RelationEdge[];
  } | null;
}

export interface VisibleKnowledgeGraph {
  act_number: number;
  nodes: CharacterProfile[];
  edges: RelationEdge[];
}

export interface ThemeDetailResponse {
  theme: ThemePack;
  visible_graphs_by_act: Record<string, VisibleKnowledgeGraph>;
}

export interface ThemeSummary {
  theme_id: string;
  title: string;
  source_work: string;
  author: string;
  era: string;
  summary: string;
  act_count: number;
  character_count: number;
  has_knowledge_graph: boolean;
}

export interface Profile {
  id: string;
  nickname: string;
  study_mode: StudyMode;
  created_at: string;
}

export interface ProgressState {
  profile_id: string;
  theme_id: string;
  study_mode: StudyMode;
  current_act: number;
  highest_unlocked_act: number;
  completed_quest_acts: number[];
  passed_quiz_acts: number[];
  off_target_turns_by_act: Record<string, number>;
  quiz_results: Record<string, boolean>;
  quiz_attempts: Record<string, number>;
}

export interface CitedSegment {
  id: string;
  classical_text: string;
  modern_translation: string;
  act_number: number;
}

export interface GuardrailAuditTrace {
  llm_mode: string;
  programmatic_citation_check: string;
  invalid_cited_ids_removed: string[];
  spoiler_guardrail_status: string;
  retry_count: number;
  guardrail_reason: string;
  epistemic_filter: {
    act_number: number;
    character_id: string;
    visible_segment_ids: string[];
    retrieved_segment_ids: string[];
    retrieval_strategy: string;
    visible_relation_count: number;
    blocked_spoiler_facts: string[];
  };
}

export interface CharacterChatResponse {
  character_id: string;
  character_name: string;
  badge: string;
  reply: string;
  cited_segments: CitedSegment[];
  quest_completed: boolean;
  off_target_turns: number;
  should_show_hint: boolean;
  hint_text: string | null;
  audit_trace: GuardrailAuditTrace;
}

export interface TutorChatResponse {
  badge: string;
  reply: string;
  cited_segments: CitedSegment[];
  audit_note: string;
}

export interface QuizSubmissionResponse {
  quiz_id: string;
  is_correct: boolean;
  attempts: number;
  answer_revealed: boolean;
  correct_option_ids: string[] | null;
  explanation: string | null;
  dimension: GSATDimension;
  related_segments: CitedSegment[];
}

export interface CharacterDialogueRecord {
  act_number: number;
  character_id: string | null;
  character_name: string | null;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface SummaryReport {
  profile_id: string;
  theme_id: string;
  study_mode: StudyMode;
  total_acts: number;
  completed_acts: number;
  total_quizzes: number;
  attempted_quizzes: number;
  correct_quizzes: number;
  first_try_correct_quizzes: number;
  character_dialogues: CharacterDialogueRecord[];
}

export interface LLMCallTrace {
  stage: string;
  model: string;
  system_prompt: string;
  user_prompt: string;
  raw_response: string;
  cleaned_response: string;
  cleaned_diff: boolean;
}

export interface LLMAuditLog {
  id: number;
  profile_id: string;
  theme_id: string;
  act_number: number;
  channel: string;
  character_id: string | null;
  provider_mode: string;
  model: string;
  calls: LLMCallTrace[];
  triggered_rules: string[];
  raw_reply: string;
  cleaned_reply: string;
  created_at: string;
}

export interface StoredChatMessage {
  id: number;
  act_number: number;
  channel: string;
  character_id: string | null;
  role: "user" | "assistant";
  content: string;
  metadata: {
    cited_segments?: CitedSegment[];
    audit_trace?: GuardrailAuditTrace;
  };
  created_at: string;
}

export type LLMProfile = "mock" | "ollama" | "uedu";

export interface LLMRuntimeConfig {
  llm_profile: LLMProfile;
  llm_mode: "mock" | "live";
  active_base_url: string;
  active_model: string;
  ollama_base_url: string;
  ollama_model: string;
  uedu_base_url: string;
  uedu_model: string;
  has_uedu_api_key: boolean;
  uedu_key_source: "env" | "runtime" | "none";
}

export interface LLMRuntimeUpdatePayload {
  llm_profile: LLMProfile;
  ollama_base_url?: string;
  ollama_model?: string;
  uedu_base_url?: string;
  uedu_model?: string;
  uedu_api_key?: string;
}

export interface OllamaModelsResponse {
  reachable: boolean;
  base_url: string;
  models: string[];
  error: string | null;
}
