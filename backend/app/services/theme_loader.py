"""Theme discovery, validation, structure-aware segment retrieval, and epistemic filtering."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.models.theme import ForbiddenSpoiler, RelationEdge, TextSegment, ThemePack


@dataclass
class EpistemicContext:
    """Filtered knowledge context visible to a character at a specific act."""

    act_number: int
    character_id: str
    visible_segments: list[TextSegment]
    segment_act_map: dict[str, int]
    retrieved_segments: list[TextSegment]
    retrieval_strategy: str
    visible_relations: list[RelationEdge]
    known_facts: list[str]
    forbidden_spoilers: list[ForbiddenSpoiler]


def _cjk_tokens(text: str) -> list[str]:
    """Tokenize Classical/Modern Chinese into unigrams + bigrams for robust matching."""
    cleaned = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)
    if not cleaned:
        return []
    tokens = list(cleaned)
    tokens.extend(cleaned[i : i + 2] for i in range(len(cleaned) - 1))
    return tokens


class ThemeRegistry:
    """Loads validated ThemePacks from themes/ and serves structure-aware context."""

    def __init__(self, themes_dir: Path, context_segment_limit: int = 24) -> None:
        self.themes_dir = themes_dir
        self.context_segment_limit = context_segment_limit
        self._themes: dict[str, ThemePack] = {}
        self.reload()

    def reload(self) -> None:
        self._themes.clear()
        if not self.themes_dir.exists():
            return
        for child in sorted(self.themes_dir.iterdir()):
            if not child.is_dir() or child.name.startswith("_"):
                continue
            theme_file = child / "theme.json"
            if not theme_file.exists():
                continue
            raw = json.loads(theme_file.read_text(encoding="utf-8"))
            pack = ThemePack.model_validate(raw)
            self._themes[pack.theme_id] = pack

    def list_themes(self) -> list[ThemePack]:
        return list(self._themes.values())

    def get_theme(self, theme_id: str) -> ThemePack:
        if theme_id not in self._themes:
            raise KeyError(f"Theme '{theme_id}' not found")
        return self._themes[theme_id]

    def visible_relations_for_stage(self, theme: ThemePack, act_number: int) -> list[RelationEdge]:
        """Return progressive KG relations visible on the student's timeline map up to act_number."""
        if not theme.knowledge_graph:
            return []
        return [
            edge
            for edge in theme.knowledge_graph.relations
            if edge.appear_act <= act_number
        ]

    def retrieve_segments(
        self,
        visible_segments: list[TextSegment],
        query: str,
        top_k: int = 6,
    ) -> tuple[list[TextSegment], str]:
        """Structure-aware segment-level retrieval (never splits a sentence/segment in half).

        - If total visible segments <= context_segment_limit (short classics like Hongmenyan),
          inject all visible segments without loss.
        - Otherwise apply BM25-style ranking over whole TextSegments + annotations.
        """
        if len(visible_segments) <= self.context_segment_limit:
            return visible_segments, "full_visible_act_injection"

        q_tokens = _cjk_tokens(query)
        if not q_tokens:
            return visible_segments[-top_k:], "structural_recency_fallback"

        docs: list[list[str]] = []
        df: Counter[str] = Counter()
        for seg in visible_segments:
            ann_text = " ".join(f"{a.term} {a.explanation}" for a in seg.annotations)
            doc_tokens = _cjk_tokens(f"{seg.speaker} {seg.classical_text} {seg.modern_translation} {ann_text}")
            docs.append(doc_tokens)
            for tok in set(doc_tokens):
                df[tok] += 1

        n_docs = len(visible_segments)
        avgdl = sum(len(d) for d in docs) / max(1, n_docs)
        k1, b = 1.5, 0.75

        scored: list[tuple[float, int, TextSegment]] = []
        q_counter = Counter(q_tokens)
        for idx, (seg, doc_tokens) in enumerate(zip(visible_segments, docs)):
            tf = Counter(doc_tokens)
            dl = len(doc_tokens)
            score = 0.0
            for term, qf in q_counter.items():
                if term not in tf:
                    continue
                idf = math.log((n_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
                num = tf[term] * (k1 + 1.0)
                den = tf[term] + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
                score += idf * (num / max(1e-6, den)) * min(qf, 2)
            scored.append((score, idx, seg))

        scored.sort(key=lambda item: (-item[0], item[1]))
        chosen = [item[2] for item in scored[:top_k]]
        # Keep chronological order so citations remain coherent
        order_map = {seg.id: idx for idx, seg in enumerate(visible_segments)}
        chosen.sort(key=lambda seg: order_map[seg.id])
        return chosen, "structure_aware_segment_bm25_rag"

    def build_epistemic_context(
        self,
        theme: ThemePack,
        act_number: int,
        character_id: str,
        query: str = "",
    ) -> EpistemicContext:
        """Assemble strictly filtered segments, KG edges, facts, and forbidden spoilers."""
        visible_segments: list[TextSegment] = []
        segment_act_map: dict[str, int] = {}

        for act in theme.acts:
            if act.act_number > act_number:
                continue
            for seg in act.segments:
                visible_segments.append(seg)
                segment_act_map[seg.id] = act.act_number

        retrieved_segments, strategy = self.retrieve_segments(visible_segments, query=query)

        visible_relations: list[RelationEdge] = []
        known_facts: list[str] = []
        forbidden_spoilers: list[ForbiddenSpoiler] = []

        if theme.knowledge_graph:
            kg = theme.knowledge_graph
            for edge in kg.relations:
                if edge.appear_act <= act_number and (
                    "*" in edge.visible_to_character_ids
                    or character_id in edge.visible_to_character_ids
                ):
                    visible_relations.append(edge)

            # Accumulate known facts for this character up to act_number
            for act_idx in range(1, act_number + 1):
                act_facts = kg.character_known_facts.get(str(act_idx), {}).get(character_id, [])
                known_facts.extend(act_facts)

            # Determine which facts are forbidden for this character at this act
            for sp in kg.forbidden_spoilers:
                if act_number < sp.reveal_act:
                    forbidden_spoilers.append(sp)
                elif sp.visible_to_character_ids and character_id not in sp.visible_to_character_ids:
                    forbidden_spoilers.append(sp)

        return EpistemicContext(
            act_number=act_number,
            character_id=character_id,
            visible_segments=visible_segments,
            segment_act_map=segment_act_map,
            retrieved_segments=retrieved_segments,
            retrieval_strategy=strategy,
            visible_relations=visible_relations,
            known_facts=known_facts,
            forbidden_spoilers=forbidden_spoilers,
        )

    def build_tutor_context(
        self,
        theme: ThemePack,
        act_number: int,
        query: str = "",
    ) -> EpistemicContext:
        """Assemble tutor context: all source text up to current act, without character-side filtering or spoilers."""
        visible_segments: list[TextSegment] = []
        segment_act_map: dict[str, int] = {}

        for act in theme.acts:
            if act.act_number > act_number:
                continue
            for seg in act.segments:
                visible_segments.append(seg)
                segment_act_map[seg.id] = act.act_number

        retrieved_segments, strategy = self.retrieve_segments(visible_segments, query=query)

        return EpistemicContext(
            act_number=act_number,
            character_id="tutor",
            visible_segments=visible_segments,
            segment_act_map=segment_act_map,
            retrieved_segments=retrieved_segments,
            retrieval_strategy=strategy,
            visible_relations=self.visible_relations_for_stage(theme, act_number),
            known_facts=[],
            forbidden_spoilers=[],
        )
