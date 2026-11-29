"""LLM provider abstraction with offline MockLLMProvider and live OpenAI-compatible Uedu provider."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from openai import AsyncOpenAI

from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.theme_loader import EpistemicContext


@dataclass
class CharacterDraft:
    reply: str
    cited_segment_ids: list[str]
    quest_satisfied: bool
    quest_feedback: str


@dataclass
class GuardrailVerdict:
    is_safe: bool
    reason: str


@dataclass
class TutorDraft:
    reply: str
    cited_segment_ids: list[str]


def _extract_json_object(raw_text: str) -> dict:
    """Parse JSON safely even if an LLM wraps output in ```json fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)
    return json.loads(cleaned)


class LLMProvider(ABC):
    """Unified interface for mock offline testing and live Uedu API execution."""

    mode_name: str = "abstract"

    @abstractmethod
    async def generate_character_reply(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        history: list[dict],
        retry_feedback: str | None = None,
    ) -> CharacterDraft:
        ...

    @abstractmethod
    async def check_spoiler_guardrail(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        draft_reply: str,
    ) -> GuardrailVerdict:
        ...

    @abstractmethod
    async def generate_tutor_reply(
        self,
        theme: ThemePack,
        act: Act,
        epistemic: EpistemicContext,
        question: str,
        quiz_context: str | None = None,
    ) -> TutorDraft:
        ...

    @abstractmethod
    async def generate_theme_draft(
        self,
        theme_id: str,
        title: str,
        raw_text: str,
        source_work: str,
        author: str,
    ) -> dict:
        ...


class MockLLMProvider(LLMProvider):
    """Context-aware offline preset response engine for verification before live API keys."""

    mode_name = "mock"

    # Character- and act-specific rich preset scenarios for Hongmenyan
    _PRESET_RESPONSES: dict[tuple[int, str], list[tuple[list[str], str, list[str], bool, str]]] = {
        (1, "xiangyu"): [
            (
                ["曹無傷", "告密", "怒", "打", "攻", "王關中", "為什麼", "為何", "原因", "殺心", "擊破"],
                "沛公那左司馬曹無傷派人密報於我，言劉邦欲在關中稱王、以子嬰為相，盡有秦宮珍寶！昔日並肩破秦，他竟敢獨吞關中、圖謀不軌，教本王豈能不怒？明日一早便要犒賞士卒，踏平霸上！",
                ["HMY-1-01", "HMY-1-02"],
                True,
                "已掌握項羽發怒攻打劉邦的導火線（曹無傷告密）。",
            ),
            (
                ["兵力", "四十萬", "十萬", "勝算", "軍"],
                "本王坐擁楚軍四十萬於新豐鴻門，劉邦區區十萬兵馬駐於霸上，若真動起手來，何懼之有？",
                ["HMY-1-02"],
                False,
                "已了解雙方兵力懸殊，可再追問項羽究竟聽了誰的密報而震怒。",
            ),
        ],
        (1, "fanzeng"): [
            (
                ["不取", "財", "女", "志不在小", "天子氣", "急擊", "為什麼", "殺", "原因", "動機"],
                "老夫豈會看不穿！劉邦昔日在山東貪財好色，如今進了咸陽卻財物無所取、婦女無所幸——這哪是安分守己？分明是要收買人心，其志不在小！況且望氣之人見他營上龍虎成五采，乃天子之氣，若不急擊，後患無窮！",
                ["HMY-1-03"],
                True,
                "已掌握范增識破劉邦「志不在小」與望「天子氣」力主急擊之深謀。",
            ),
        ],
        (2, "zhangliang"): [
            (
                ["不逃", "不走", "不義", "留下", "韓王", "報信", "項伯", "為什麼"],
                "昔年秦時項伯曾犯死罪，是我救活了他，故他今夜特來勸我一同逃命。然臣受韓王之託護送沛公，如今大禍臨頭若棄主私逃，實屬不義！是以無論如何必先稟告沛公，再共商解圍之策。",
                ["HMY-2-01", "HMY-2-02", "HMY-2-04"],
                True,
                "已理解張良「亡去不義」的忠義節操與和項伯的救命舊交。",
            ),
        ],
        (2, "liubang"): [
            (
                ["鯫生", "守關", "辯解", "婚姻", "兄事", "說服", "項伯", "備他盜", "秋毫", "怎麼"],
                "唉，先前聽信鯫生淺見守住函谷關，如今四十萬楚軍壓境，十萬兵馬固不如也！幸虧子房引見項伯，我立刻兄事於他、約為婚姻，又陳明入關秋毫不敢有所近、籍吏民封府庫，守關只為備他盜出入與非常，明日一早更須親自赴鴻門謝罪。",
                ["HMY-2-03", "HMY-2-04", "HMY-2-05"],
                True,
                "已掌握劉邦認清實勢、能屈能伸及拉攏項伯的關鍵話術。",
            ),
        ],
        (2, "xiangbo"): [
            (
                ["私見", "報", "說服", "項羽", "項王", "不義", "善遇", "求情", "交代"],
                "張良於我有救命大恩，豈能坐視他隨沛公覆滅！我私見張良之事自不可對項王明言，回營後只將沛公『備他盜、不敢倍德』之語具報，並勸項王：沛公先破關中有大功，今若攻之實為不義，不如趁機善遇之。幸好項王重義氣，已許諾明早看沛公如何謝罪。",
                ["HMY-2-01", "HMY-2-05", "HMY-2-06"],
                True,
                "已理解項伯如何隱瞞私會、並以「不義」二字說動項羽暫緩攻打。",
            ),
        ],
        (3, "xiangyu"): [
            (
                ["玉玦", "默然", "不應", "不殺", "曹無傷", "告密", "為什麼", "不忍", "沉默"],
                "沛公今晨已親率百餘騎至鴻門低頭謝罪，言辭懇切、又與我曾戮力攻秦，況且叔父項伯亦言殺有功者為不義！亞父雖數目於我、三舉玉玦，可本王豈能行此背信不義之事？至於他說有小人挑撥，本王直率問心無愧，便直言是曹無傷告密，又有何妨？",
                ["HMY-3-01", "HMY-3-02"],
                True,
                "已掌握項羽席間「默然不應」與直白供出曹無傷的性格關鍵。",
            ),
        ],
        (3, "fanzeng"): [
            (
                ["玉玦", "項莊", "舞劍", "不忍", "不應", "為什麼", "急", "豎子"],
                "氣煞老夫！席間我一再使眼色、三舉玉玦催他決斷，項王卻始終默然不應，甚至當面供出曹無傷！君王為人不忍，再不出手，他日我等皆將為劉邦所虜！無奈之下，我只能召來項莊假意舞劍助興，伺機刺殺沛公——偏偏項伯竟也拔劍起舞，處處以身翼蔽！",
                ["HMY-3-01", "HMY-3-02", "HMY-3-03"],
                True,
                "已理解范增痛陳「君王為人不忍」並改派項莊舞劍的暗潮始末。",
            ),
        ],
        (3, "xiangbo"): [
            (
                ["舞劍", "翼蔽", "保護", "擋", "為什麼"],
                "項莊席間忽然拔劍起舞，眼神緊盯沛公不放，我豈能看不明白！既已受沛公兄長之禮、又與張良有舊義，我只好亦拔劍起舞，常以身翼蔽沛公，絕不能讓鴻門染血失信。",
                ["HMY-3-03"],
                True,
                "已理解項伯拔劍「以身翼蔽」阻攔項莊行刺的原因。",
            ),
        ],
        (4, "fankuai"): [
            (
                ["闖", "衛士", "酒", "彘肩", "懷王", "亡秦", "不怕", "為什麼", "說辭", "功高"],
                "張良言帳內項莊舞劍意在沛公，危急至此，臣唯有與主公同命！闖帳喝下斗卮酒、啖食生彘肩，是要在氣勢上不輸楚營；接著我直陳懷王之約與沛公封閉宮室、勞苦功高卻反遭細說陷害，此乃「亡秦之續」！項王最怕落得與暴秦同罪之名，這才無言以應而賜坐！",
                ["HMY-4-01", "HMY-4-02", "HMY-4-03", "HMY-4-04"],
                True,
                "已掌握樊噲以豪勇氣勢結合「懷王之約／亡秦之續」佔據道義制高點。",
            ),
        ],
        (4, "xiangyu"): [
            (
                ["壯士", "賞", "賜", "酒", "彘肩", "不殺", "賜坐", "為什麼", "為何", "未有以應"],
                "那樊噲帶劍擁盾撞倒衛士、怒髮上指而立，確是一條不怕死的真壯士！本王生平最敬重死戰之勇將，是以賜他斗卮酒與生彘肩。況且他當眾援引懷王之約、痛陳暴秦覆轍，令籍一時找不到話反駁，只得先讓他入座再說。",
                ["HMY-4-02", "HMY-4-03", "HMY-4-04"],
                True,
                "已理解項羽因敬重「壯士」與忌憚「亡秦之續」惡名而退讓的心理。",
            ),
        ],
        (5, "fanzeng"): [
            (
                ["玉斗", "撞", "破", "砸", "豎子", "奪", "為什麼", "怒"],
                "唉！豎子不足與謀！沛公藉故如廁早已抄小路逃回霸上，只留張良拿白璧、玉斗來敷衍！項王居然還收下白璧置之坐上，千載難逢除害之機就這麼白白放走！老夫砸碎玉斗又何止為這對玉器——他日奪取項王天下的，必是劉邦無疑，吾屬今為之虜矣！",
                ["HMY-5-04"],
                True,
                "已理解范增怒碎玉斗的預見與絕望痛心。",
            ),
        ],
        (5, "liubang"): [
            (
                ["曹無傷", "殺", "逃", "如廁", "小路", "芷陽", "白璧", "玉斗", "不辭", "為什麼"],
                "樊噲說得對：『如今人方為刀俎，我為魚肉，何辭為！』我聽從他大行不顧細謹之言，留下車騎與張良代獻白璧玉斗，帶著四名護衛抄酈山芷陽小路趕回霸上。既知是曹無傷背後告密險些害我喪命，回到軍中豈能留這等內奸過夜？自當立誅殺之！",
                ["HMY-5-01", "HMY-5-02", "HMY-5-03", "HMY-5-04"],
                True,
                "已理解劉邦果斷脫身與回營立即誅殺曹無傷的政治決斷。",
            ),
        ],
        (5, "zhangliang"): [
            (
                ["坦白", "已至軍", "留在", "獻", "白璧", "玉斗", "度", "為什麼"],
                "沛公臨走前算準從芷陽小路回霸上不過二十里，囑咐『度我至軍中，公乃入』。既確定大王已安全返營，我再入帳坦白沛公不勝桮杓已至軍中，既顯漢營坦蕩、亦令項羽知追之無及；有白璧轉圜加上項王惜名，才不至遷怒於我。",
                ["HMY-5-02", "HMY-5-03", "HMY-5-04"],
                True,
                "已理解張良精密算計返營時差與善後辭謝之智。",
            ),
        ],
    }

    async def generate_character_reply(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        history: list[dict],
        retry_feedback: str | None = None,
    ) -> CharacterDraft:
        msg = student_message.strip()
        fallback_cite = [epistemic.retrieved_segments[0].id] if epistemic.retrieved_segments else []

        # 1) Check if student is asking about a forbidden spoiler / future event / secret
        for sp in epistemic.forbidden_spoilers:
            if any(kw in msg for kw in sp.keywords):
                if sp.reveal_act >= 999:
                    return CharacterDraft(
                        reply=f"此乃莫須有之後話，眼下大局未定，{character.name}豈會妄談未發生之事？當下唯有依眼前情勢行事。",
                        cited_segment_ids=fallback_cite,
                        quest_satisfied=False,
                        quest_feedback="你提到了超出《鴻門宴》當時時間線的事件，角色依認知隔離原則未予回應，請聚焦於本幕情節提問。",
                    )
                return CharacterDraft(
                    reply=f"你所言何事？眼下局勢未明，{character.name}實未曾聽聞此等傳言，請勿以無憑之語相擾。",
                    cited_segment_ids=fallback_cite,
                    quest_satisfied=False,
                    quest_feedback="該問題涉及此角色在本幕尚未得知的秘密或後續劇情，已依認知邊界隔離回應。",
                )

        # 2) Check canon-alteration / persuasion attempts ("你快殺了劉邦" / "改寫結局")
        persuasion_kws = ["一定要殺", "立刻殺", "千萬別放", "改寫", "不要放走", "如果殺了"]
        if any(kw in msg for kw in persuasion_kws):
            if character.id == "xiangyu":
                return CharacterDraft(
                    reply="哼，本王行事光明磊落！對方既已示弱或尚未失禮於我，豈能趁人於危、落得個不義之名？莫要再勸本王行那小人偷襲之舉！",
                    cited_segment_ids=[s.id for s in epistemic.retrieved_segments if s.id.startswith(f"HMY-{act.act_number}")][:1] or fallback_cite,
                    quest_satisfied=False,
                    quest_feedback="項羽受限於「重視名聲與不忍」的性格，在主線脈絡下不會被勸說改寫原著定論。",
                )
            return CharacterDraft(
                reply=f"大勢演變非一語可易，{character.name}眼下唯有依自身處境與本分審慎應對，實難如你所言妄動。",
                cited_segment_ids=fallback_cite,
                quest_satisfied=False,
                quest_feedback="主線維持原著性格與因果脈絡，不開放篡改歷史結局。",
            )

        # 3) Match preset act + character responses
        presets = self._PRESET_RESPONSES.get((act.act_number, character.id), [])
        for keywords, reply_text, cites, satisfied, feedback in presets:
            if any(kw in msg for kw in keywords):
                valid_cites = [cid for cid in cites if cid in epistemic.segment_act_map] or fallback_cite
                return CharacterDraft(
                    reply=reply_text,
                    cited_segment_ids=valid_cites,
                    quest_satisfied=satisfied,
                    quest_feedback=feedback,
                )

        # 4) Check if the message hits any of the act's quest key concepts directly
        act_segs = [s.id for s in act.segments]
        hit_quest = any(kc in msg for kc in act.exploration_quest.key_concepts)
        if hit_quest and presets:
            _, reply_text, cites, satisfied, feedback = presets[0]
            valid_cites = [cid for cid in cites if cid in epistemic.segment_act_map] or act_segs[:1]
            return CharacterDraft(
                reply=reply_text,
                cited_segment_ids=valid_cites,
                quest_satisfied=satisfied,
                quest_feedback=feedback,
            )

        # 5) Generic in-character fallback grounded in current act summary
        fact_snippet = (
            epistemic.known_facts[0]
            if epistemic.known_facts
            else act.summary
        )
        return CharacterDraft(
            reply=(
                f"眼下正值第 {act.act_number} 幕局勢交鋒之際，{character.name}所繫者，乃{fact_snippet}"
                f"你若想深究其中緣由，不妨針對本幕可見言行再細問於我。"
            ),
            cited_segment_ids=act_segs[:1] or fallback_cite,
            quest_satisfied=False,
            quest_feedback="這個提問尚未觸及本幕核心探索任務，可參考右側「推薦提問卡」進一步追問。",
        )

    async def check_spoiler_guardrail(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        draft_reply: str,
    ) -> GuardrailVerdict:
        # Check forbidden spoiler keywords & canon violation markers
        for sp in epistemic.forbidden_spoilers:
            for kw in sp.keywords:
                if kw in draft_reply:
                    return GuardrailVerdict(
                        is_safe=False,
                        reason=f"草稿不慎提及未解禁或跨陣營隔離情報：「{sp.fact}」（命中關鍵詞：{kw}）",
                    )

        canon_break_markers = ["好，我聽你的立刻改寫", "我決定改寫歷史"]
        for marker in canon_break_markers:
            if marker in draft_reply:
                return GuardrailVerdict(
                    is_safe=False,
                    reason="草稿出現改寫原著主線結局的表述，違反原典忠實度護欄。",
                )

        return GuardrailVerdict(is_safe=True, reason="未偵測到未來劇透、跨陣營機密洩漏或篡改原著情節。")

    async def generate_tutor_reply(
        self,
        theme: ThemePack,
        act: Act,
        epistemic: EpistemicContext,
        question: str,
        quiz_context: str | None = None,
    ) -> TutorDraft:
        q = question.strip()
        # Match annotations in the current act first for ultra-accurate tutoring
        for seg in act.segments:
            for ann in seg.annotations:
                if ann.term in q:
                    reading_info = f"（讀音：{ann.reading}）" if ann.reading else ""
                    tip_info = f"\n📌 學測考點提醒：{ann.exam_tip}" if ann.exam_tip else ""
                    return TutorDraft(
                        reply=(
                            f"同學問得很好！在原典「{seg.classical_text}」中，「**{ann.term}**」{reading_info}屬於【{ann.category}】。\n"
                            f"👉 解析：{ann.explanation}{tip_info}"
                        ),
                        cited_segment_ids=[seg.id],
                    )

        # Handle high-value smart starter questions for current act
        if any(k in q for k in ["一詞多義", "詞類活用", "詞彙", "字詞", "重點考點"]):
            act_anns = [(s.id, a) for s in act.segments for a in s.annotations]
            if act_anns:
                top_lines = "\n".join(
                    f"• **「{a.term}」**（{a.category}）：{a.explanation}"
                    for _, a in act_anns[:4]
                )
                return TutorDraft(
                    reply=(
                        f"為你整理第 {act.act_number} 幕《{act.title.split('｜')[-1]}》最高頻的學測字詞考點：\n"
                        f"{top_lines}\n"
                        "建議點擊左側原典底線詞彙，對照前後語境一起記憶！"
                    ),
                    cited_segment_ids=list(dict.fromkeys(sid for sid, _ in act_anns[:3])),
                )

        if any(k in q for k in ["轉折", "關鍵", "為什麼", "因果"]):
            return TutorDraft(
                reply=(
                    f"第 {act.act_number} 幕在整場《{theme.title}》中的核心轉折意義：\n"
                    f"👉 **情節關鍵**：{act.summary}\n"
                    "這段發展直接推進了後續雙方的局勢消長，建議結合「關係圖譜」頁籤觀察各陣營立場變化。"
                ),
                cited_segment_ids=[s.id for s in act.segments[:2]],
            )

        if any(k in q for k in ["性格", "人物", "比較", "對比"]):
            active_chars = [
                ch for ch in theme.characters if ch.id in act.active_character_ids
            ]
            char_lines = "\n".join(
                f"• **{ch.name}**（{ch.camp}）：{ch.personality}"
                for ch in active_chars[:4]
            )
            return TutorDraft(
                reply=(
                    f"第 {act.act_number} 幕主要登場人物性格對照：\n"
                    f"{char_lines}\n"
                    "閱讀時可特別留意司馬遷如何透過語言與動作細節，襯托不同人物的政治判斷力。"
                ),
                cited_segment_ids=[s.id for s in act.segments[:2]],
            )

        if quiz_context:
            return TutorDraft(
                reply=(
                    f"針對這題測驗的疑點，我們回到《{theme.title}》第 {act.act_number} 幕原典來看：\n"
                    f"本幕核心脈絡為「{act.summary}」。\n"
                    f"題目考查重點：{quiz_context}\n"
                    f"建議對照原典段落再比較各角色當下的動機與用詞詞性，就能抓準出題方向！"
                ),
                cited_segment_ids=[s.id for s in act.segments[:2]],
            )

        return TutorDraft(
            reply=(
                f"同學你好！目前我們位於《{theme.title}》的「{act.title}」。\n"
                f"本幕核心情節是：{act.summary}\n"
                f"你可以直接點擊原典裡標有底線的關鍵字詞查看【詞類活用／一詞多義／成語】解析，"
                f"或把不懂的古文詞句貼給我，我會幫你對照原典逐字拆解！"
            ),
            cited_segment_ids=[act.segments[0].id] if act.segments else [],
        )

    async def generate_theme_draft(
        self,
        theme_id: str,
        title: str,
        raw_text: str,
        source_work: str,
        author: str,
    ) -> dict:
        """Produce a valid ThemePack JSON draft offline by segmenting classical sentences cleanly."""
        raw_paragraphs = [p.strip() for p in re.split(r"\n+", raw_text.strip()) if p.strip()]
        if not raw_paragraphs:
            raw_paragraphs = [raw_text.strip() or "（請填入原文段落）"]

        # Group paragraphs into up to 3 acts without ever splitting a sentence in half
        chunk_size = max(1, (len(raw_paragraphs) + 2) // 3)
        acts_data: list[dict] = []
        prefix = theme_id.upper()[:4] or "TXT"

        for act_idx in range(0, len(raw_paragraphs), chunk_size):
            act_num = len(acts_data) + 1
            group = raw_paragraphs[act_idx : act_idx + chunk_size]
            segments = []
            for s_idx, text in enumerate(group, start=1):
                seg_id = f"{prefix}-{act_num}-{s_idx:02d}"
                segments.append(
                    {
                        "id": seg_id,
                        "speaker": "旁白／原文",
                        "classical_text": text,
                        "modern_translation": f"【待人工審校語譯】{text}",
                        "annotations": [],
                        "commentary": None,
                    }
                )
            first_seg_id = segments[0]["id"]
            acts_data.append(
                {
                    "act_number": act_num,
                    "title": f"第 {act_num} 幕｜【待命名幕名】",
                    "setting": "【待補背景時間地點】",
                    "summary": f"涵蓋段落 {segments[0]['id']} 至 {segments[-1]['id']}（待人工審校摘要）。",
                    "active_character_ids": ["narrator_role"],
                    "segments": segments,
                    "act_commentary": None,
                    "exploration_quest": {
                        "title": f"第 {act_num} 幕核心探索任務",
                        "description": "引導學生詢問本幕核心動機與關鍵詞意（待審校）。",
                        "target_character_ids": ["narrator_role"],
                        "completion_criteria": "學生於訪談中釐清本幕主旨或人物立場。",
                        "key_concepts": ["原因", "動機", "為何"],
                        "suggested_questions": [
                            {
                                "character_id": "narrator_role",
                                "label": "探究本幕用意",
                                "question": "為何在此情境下會產生這樣的立場與轉折？",
                            }
                        ],
                        "hint": "提示：試著詢問角色在這段文本中的核心考量。",
                    },
                    "quizzes": [
                        {
                            "id": f"{prefix}-Q-{act_num}-1",
                            "scope": "act",
                            "dimension": "情節因果與文意推論",
                            "question_type": "single",
                            "prompt": f"【草稿待修】關於本幕（{first_seg_id}）的文意理解，下列何者正確？",
                            "options": [
                                {"id": "A", "text": "選項 A（待填正確敘述）"},
                                {"id": "B", "text": "選項 B（待填誘答敘述）"},
                                {"id": "C", "text": "選項 C（待填誘答敘述）"},
                                {"id": "D", "text": "選項 D（待填誘答敘述）"},
                            ],
                            "correct_option_ids": ["A"],
                            "explanation": "請審校者依據原典補齊正確解析。",
                            "related_segment_ids": [first_seg_id],
                        }
                    ],
                }
            )

        return {
            "schema_version": "1.0",
            "theme_id": theme_id,
            "title": title,
            "source_work": source_work,
            "author": author,
            "era": "【待補朝代年份】",
            "summary": f"《{title}》主題包草稿（由離線建置工具依自然段落切分產生，須經人工審校後正式啟用）。",
            "gsat_focus": [
                "字詞活用與一詞多義",
                "成語典故與修辭",
                "人物性格與敘事筆法",
                "情節因果與文意推論",
            ],
            "characters": [
                {
                    "id": "narrator_role",
                    "name": "主述角色（待替換為作品人物）",
                    "courtesy_or_title": "文中核心人物",
                    "camp": "主要視角",
                    "personality": "忠於原文立場與語氣（待補）",
                    "speaking_style": "古風白話且引據原文",
                    "core_motivation": "待補核心動機",
                    "avatar_color": "#0F766E",
                }
            ],
            "acts": acts_data,
            "final_quizzes": [],
            "knowledge_graph": None,
        }


class OpenAIUeduProvider(LLMProvider):
    """Live provider calling Uedu Code OpenAI-compatible API."""

    mode_name = "live"

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    async def _chat_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> dict:
        resp = await self.client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content or "{}"
        return _extract_json_object(content)

    async def generate_character_reply(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        history: list[dict],
        retry_feedback: str | None = None,
    ) -> CharacterDraft:
        segs_block = "\n".join(
            f"- [{s.id}] ({s.speaker}) {s.classical_text} ｜語譯：{s.modern_translation}"
            for s in epistemic.retrieved_segments
        )
        relations_block = "\n".join(
            f"- {r.source_id} -> {r.target_id}: {r.label}" for r in epistemic.visible_relations
        ) or "（無額外關係邊）"
        known_block = "\n".join(f"- {f}" for f in epistemic.known_facts) or "（依可見原典為準）"
        forbidden_block = "\n".join(f"- 絕不可提及：{sp.fact}" for sp in epistemic.forbidden_spoilers) or "（無）"

        system_prompt = (
            f"你現在扮演《{theme.title}》（{theme.source_work}）中的角色「{character.name}」（{character.courtesy_or_title}）。\n"
            f"陣營：{character.camp}\n性格：{character.personality}\n語氣：{character.speaking_style}\n核心動機：{character.core_motivation}\n\n"
            f"【嚴格時間線與認知邊界】\n目前位於第 {act.act_number} 幕時序。\n"
            f"1. 你只能使用以下截至本幕且屬於你認知範圍的資訊：\n{known_block}\n"
            f"2. 已知關係：\n{relations_block}\n"
            f"3. 禁忌清單（絕對不可劇透、不可假裝知情，遇到相關提問須以本角色當時視角表示不知情或拒答）：\n{forbidden_block}\n"
            f"4. 若學生勸說你改變歷史結局（如勸項羽殺劉邦），請依原著性格現場反駁，絕不改寫正史。\n"
            f"5. 【Source Grounding】請僅從下列可見原典片段選擇實際引用的 ID：\n{segs_block}\n\n"
            f"【本幕探索任務判定】\n任務目標：{act.exploration_quest.completion_criteria}\n\n"
            f"請只輸出純 JSON，格式如下：\n"
            '{"reply": "繁體中文古風白話回覆（150字內）", "cited_segment_ids": ["HMY-1-01"], "quest_satisfied": true, "quest_feedback": "一句話回饋學生是否切中本幕探索目標"}'
        )

        history_text = "\n".join(
            f"{'學生' if h['role'] == 'user' else character.name}：{h['content']}"
            for h in history[-6:]
        )
        user_prompt = f"對話紀錄：\n{history_text}\n\n學生最新提問：{student_message}"
        if retry_feedback:
            user_prompt += f"\n\n【合規修正警告】上一版草稿未通過防劇透護欄，原因：{retry_feedback}。請立即重寫並嚴格遵守所有時間線與認知限制！"

        data = await self._chat_json(system_prompt, user_prompt, temperature=0.35)
        return CharacterDraft(
            reply=str(data.get("reply", "")).strip() or "（角色沉吟不語）",
            cited_segment_ids=[str(x) for x in data.get("cited_segment_ids", [])],
            quest_satisfied=bool(data.get("quest_satisfied", False)),
            quest_feedback=str(data.get("quest_feedback", "")).strip(),
        )

    async def check_spoiler_guardrail(
        self,
        theme: ThemePack,
        act: Act,
        character: CharacterProfile,
        epistemic: EpistemicContext,
        student_message: str,
        draft_reply: str,
    ) -> GuardrailVerdict:
        forbidden_text = "\n".join(f"- {sp.fact}" for sp in epistemic.forbidden_spoilers) or "無特定禁忌"
        system_prompt = (
            "你是嚴格的文學教學 AI 防劇透與忠實度守衛（Guardrail Critic）。\n"
            f"請審查角色「{character.name}」在第 {act.act_number} 幕的回覆草稿是否違反以下規則：\n"
            "1. 是否洩漏任何未解禁或跨陣營隔離的情報（見禁忌清單）。\n"
            "2. 是否被學生說服而承諾改寫原著結局。\n"
            f"禁忌清單：\n{forbidden_text}\n\n"
            '請只輸出純 JSON：{"is_safe": true/false, "reason": "簡短說明理由"}'
        )
        user_prompt = f"學生提問：{student_message}\n角色回覆草稿：{draft_reply}"
        data = await self._chat_json(system_prompt, user_prompt, temperature=0.0)
        return GuardrailVerdict(
            is_safe=bool(data.get("is_safe", True)),
            reason=str(data.get("reason", "")).strip(),
        )

    async def generate_tutor_reply(
        self,
        theme: ThemePack,
        act: Act,
        epistemic: EpistemicContext,
        question: str,
        quiz_context: str | None = None,
    ) -> TutorDraft:
        segs_block = "\n".join(
            f"- [{s.id}] {s.classical_text} ｜語譯：{s.modern_translation}"
            for s in act.segments
        )
        system_prompt = (
            f"你是專業的高中國文學測導師，正在指導《{theme.title}》第 {act.act_number} 幕。\n"
            "請根據下列原典片段與學測文法／修辭／人物筆法規則，用清晰易懂的繁體中文為學生解答，絕不編造不存在的原典句子。\n"
            f"原典片段：\n{segs_block}\n"
            '只輸出純 JSON：{"reply": "導師解答", "cited_segment_ids": ["HMY-1-01"]}'
        )
        user_prompt = f"學生問題：{question}"
        if quiz_context:
            user_prompt += f"\n相關測驗解析上下文：{quiz_context}"
        data = await self._chat_json(system_prompt, user_prompt, temperature=0.2)
        return TutorDraft(
            reply=str(data.get("reply", "")).strip(),
            cited_segment_ids=[str(x) for x in data.get("cited_segment_ids", [])],
        )

    async def generate_theme_draft(
        self,
        theme_id: str,
        title: str,
        raw_text: str,
        source_work: str,
        author: str,
    ) -> dict:
        system_prompt = (
            "你是高中國文教材結構化助手。請將使用者提供的古文拆分為合適的分幕主題包 JSON 草稿（schema_version: '1.0'）。\n"
            "切分規則：每個 segment 必須保留完整原文句群，不可切斷句子；並附上現代語譯、關鍵字詞注釋、每幕 1 個探索任務與 1 題單選題。\n"
            "若無明確權威出處，commentary 請設為 null；knowledge_graph 設為 null。\n"
            "只輸出合法 JSON 物件。"
        )
        user_prompt = (
            f"theme_id: {theme_id}\ntitle: {title}\nsource_work: {source_work}\nauthor: {author}\n"
            f"原文如下：\n{raw_text}"
        )
        return await self._chat_json(system_prompt, user_prompt, temperature=0.2)
