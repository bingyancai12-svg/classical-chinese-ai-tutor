"""Pydantic schemas for declarative literary theme packs.

Required fields stay minimal so non-engineers can add new classical texts
easily, while optional knowledge-graph and epistemic rules enhance multi-camp
narratives such as Hongmenyan.
"""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator


AnnotationCategory = Literal[
    "一詞多義",
    "詞類活用",
    "成語典故",
    "重要詞義",
    "人物性格與敘事筆法",
]

GSATDimension = Literal[
    "字詞活用與一詞多義",
    "成語典故與修辭",
    "人物性格與敘事筆法",
    "情節因果與文意推論",
]

RelationType = Literal["ally", "rival", "secret", "counsel", "kinship"]


class VocabAnnotation(BaseModel):
    """Clickable classical Chinese word/idiom/rhetoric explanation."""

    term: str = Field(..., min_length=1, description="原文中被標記的詞彙或短句")
    reading: str | None = Field(default=None, description="重要破音字注音")
    category: AnnotationCategory
    explanation: str = Field(..., min_length=1)


class SourcedCommentary(BaseModel):
    """Optional literary commentary that MUST carry an authoritative source."""

    content: str = Field(..., min_length=1)
    source: str = Field(..., min_length=2, description="權威出處來源（必填，不得留空）")


class TextSegment(BaseModel):
    """Atomic non-splittable canonical text unit for stage display & grounding."""

    id: str = Field(..., min_length=3, description="唯一片段編號，如 HMY-1-01")
    speaker: str = Field(..., min_length=1)
    classical_text: str = Field(..., min_length=1)
    modern_translation: str = Field(..., min_length=1)
    annotations: list[VocabAnnotation] = Field(default_factory=list)
    commentary: SourcedCommentary | None = Field(
        default=None,
        description="選填賞析，若有值則必須附上明確來源",
    )


class SuggestedQuestion(BaseModel):
    """Anti-stuck starter prompt card for Mode 1."""

    character_id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)


class ExplorationQuest(BaseModel):
    """Mode 1 per-act interview mission."""

    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    target_character_ids: list[str] = Field(..., min_length=1)
    completion_criteria: str = Field(..., min_length=1)
    key_concepts: list[str] = Field(default_factory=list)
    suggested_questions: list[SuggestedQuestion] = Field(default_factory=list)
    hint: str = Field(..., min_length=1)


class QuizOption(BaseModel):
    """Single option in a deterministic GSAT objective question."""

    id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)


class QuizQuestion(BaseModel):
    """Deterministic objective GSAT question with fixed explanation."""

    id: str = Field(..., min_length=1)
    scope: Literal["act", "final_synthesis"] = "act"
    dimension: GSATDimension
    question_type: Literal["single", "multiple"] = "single"
    prompt: str = Field(..., min_length=1)
    options: list[QuizOption] = Field(..., min_length=2)
    correct_option_ids: list[str] = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    related_segment_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_correct_options(self) -> "QuizQuestion":
        option_ids = {opt.id for opt in self.options}
        invalid = [cid for cid in self.correct_option_ids if cid not in option_ids]
        if invalid:
            raise ValueError(f"Quiz {self.id} has invalid correct_option_ids: {invalid}")
        if self.question_type == "single" and len(self.correct_option_ids) != 1:
            raise ValueError(f"Single-choice quiz {self.id} must have exactly 1 correct answer")
        return self


class Act(BaseModel):
    """A single narrative act in the literary work."""

    act_number: int = Field(..., ge=1)
    title: str = Field(..., min_length=1)
    setting: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    active_character_ids: list[str] = Field(..., min_length=1)
    segments: list[TextSegment] = Field(..., min_length=1)
    act_commentary: SourcedCommentary | None = Field(
        default=None,
        description="選填幕級賞析（須附明確權威出處）",
    )
    exploration_quest: ExplorationQuest
    quizzes: list[QuizQuestion] = Field(default_factory=list)


class CharacterProfile(BaseModel):
    """Character persona and camp metadata."""

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    courtesy_or_title: str = Field(..., min_length=1)
    camp: str = Field(..., min_length=1)
    personality: str = Field(..., min_length=1)
    speaking_style: str = Field(..., min_length=1)
    first_person_pronouns: list[str] = Field(
        default_factory=list,
        description="選填：角色專屬第一人稱自稱清單（例如：['臣', '在下']）",
    )
    core_motivation: str = Field(..., min_length=1)
    avatar_color: str = Field(default="#9A3412")


class RelationEdge(BaseModel):
    """Optional relationship graph edge revealed progressively by act."""

    id: str = Field(..., min_length=1)
    source_id: str = Field(..., min_length=1)
    target_id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    relation_type: RelationType
    appear_act: int = Field(..., ge=1)
    visible_to_character_ids: list[str] = Field(
        default_factory=lambda: ["*"],
        description="['*'] 表示場上公開可見；否則僅限清單內角色知情",
    )
    note: str = Field(default="")


class ForbiddenSpoiler(BaseModel):
    """Information-asymmetry & future-plot guardrail entry."""

    id: str = Field(..., min_length=1)
    fact: str = Field(..., min_length=1)
    keywords: list[str] = Field(..., min_length=1)
    reveal_act: int = Field(
        ...,
        ge=1,
        description="最早於第幾幕解禁；若為 999 代表整篇時間線內皆不得提及",
    )
    visible_to_character_ids: list[str] = Field(
        default_factory=list,
        description="即使到了 reveal_act 後，哪些角色才看得到此秘密；空陣列代表所有人於 reveal_act 後皆可見",
    )


class KnowledgeGraphConfig(BaseModel):
    """Optional tiered knowledge graph & epistemic isolation rules."""

    relations: list[RelationEdge] = Field(default_factory=list)
    character_known_facts: dict[str, dict[str, list[str]]] = Field(
        default_factory=dict,
        description="act_number (字串) -> character_id -> 該角色截至該幕已知事實",
    )
    forbidden_spoilers: list[ForbiddenSpoiler] = Field(default_factory=list)


class ThemePack(BaseModel):
    """Complete declarative theme pack for a classical literary work."""

    schema_version: str = Field(default="1.0")
    theme_id: str = Field(..., pattern=r"^[a-z0-9_-]+$")
    title: str = Field(..., min_length=1)
    source_work: str = Field(..., min_length=1)
    author: str = Field(..., min_length=1)
    era: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    gsat_focus: list[str] = Field(default_factory=list)
    characters: list[CharacterProfile] = Field(..., min_length=1)
    acts: list[Act] = Field(..., min_length=1)
    final_quizzes: list[QuizQuestion] = Field(default_factory=list)
    knowledge_graph: KnowledgeGraphConfig | None = Field(
        default=None,
        description="選填進階模組：人物關係網與逐幕認知隔離規則",
    )

    @model_validator(mode="after")
    def validate_references(self) -> "ThemePack":
        char_ids = {c.id for c in self.characters}
        segment_ids: set[str] = set()
        expected_act = 1
        for act in self.acts:
            if act.act_number != expected_act:
                raise ValueError(
                    f"Act numbers must be sequential starting at 1; got {act.act_number}"
                )
            expected_act += 1
            for cid in act.active_character_ids:
                if cid not in char_ids:
                    raise ValueError(f"Act {act.act_number} references unknown character {cid}")
            for tcid in act.exploration_quest.target_character_ids:
                if tcid not in char_ids:
                    raise ValueError(
                        f"Act {act.act_number} quest references unknown character {tcid}"
                    )
            for sq in act.exploration_quest.suggested_questions:
                if sq.character_id not in char_ids:
                    raise ValueError(
                        f"Suggested question references unknown character {sq.character_id}"
                    )
            for seg in act.segments:
                if seg.id in segment_ids:
                    raise ValueError(f"Duplicate segment id: {seg.id}")
                segment_ids.add(seg.id)
                for ann in seg.annotations:
                    if ann.term not in seg.classical_text:
                        raise ValueError(
                            f"Segment {seg.id} annotation term '{ann.term}' not found in classical_text"
                        )
            for quiz in act.quizzes:
                for sid in quiz.related_segment_ids:
                    if sid not in segment_ids:
                        raise ValueError(
                            f"Quiz {quiz.id} references unknown/future segment {sid}"
                        )

        for quiz in self.final_quizzes:
            for sid in quiz.related_segment_ids:
                if sid not in segment_ids:
                    raise ValueError(f"Final quiz {quiz.id} references unknown segment {sid}")

        if self.knowledge_graph:
            valid_act_keys = {str(a.act_number) for a in self.acts}
            for edge in self.knowledge_graph.relations:
                if edge.source_id not in char_ids or edge.target_id not in char_ids:
                    raise ValueError(
                        f"Relation {edge.id} references unknown character ({edge.source_id} -> {edge.target_id})"
                    )
                for cid in edge.visible_to_character_ids:
                    if cid != "*" and cid not in char_ids:
                        raise ValueError(
                            f"Relation {edge.id} visible_to_character_ids references unknown character {cid}"
                        )
            for act_key, facts_by_char in self.knowledge_graph.character_known_facts.items():
                if act_key not in valid_act_keys:
                    raise ValueError(
                        f"character_known_facts references unknown act key '{act_key}'"
                    )
                for cid in facts_by_char:
                    if cid not in char_ids:
                        raise ValueError(
                            f"character_known_facts act {act_key} references unknown character {cid}"
                        )
            for spoiler in self.knowledge_graph.forbidden_spoilers:
                for cid in spoiler.visible_to_character_ids:
                    if cid not in char_ids:
                        raise ValueError(
                            f"ForbiddenSpoiler {spoiler.id} visible_to_character_ids references unknown character {cid}"
                        )
        return self
