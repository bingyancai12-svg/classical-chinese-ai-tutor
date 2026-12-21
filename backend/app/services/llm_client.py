"""LLM provider abstraction with offline MockLLMProvider and live OpenAI-compatible Uedu provider."""

from __future__ import annotations

import contextvars
import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from openai import AsyncOpenAI

from app.models.theme import Act, CharacterProfile, ThemePack
from app.services.theme_loader import EpistemicContext

if TYPE_CHECKING:
    from app.config import Settings


@dataclass
class CharacterDraft:
    reply: str
    cited_segment_ids: list[str]
    quest_satisfied: bool


@dataclass
class GuardrailVerdict:
    is_safe: bool
    reason: str


@dataclass
class TutorDraft:
    reply: str
    cited_segment_ids: list[str]


TUTOR_OUT_OF_SCOPE_REPLY = (
    "抱歉，這個問題超出本課原典、背景、角色心境與題目解析的範圍，我無法回答。"
    "請改問與本課內容相關的問題。"
)

_call_log_collector: contextvars.ContextVar[list[dict] | None] = contextvars.ContextVar(
    "_call_log_collector", default=None
)
_API_KEY_PATTERN = re.compile(
    r"(sk-[A-Za-z0-9_\-]{12,}|Bearer\s+[A-Za-z0-9_\-\.]{12,}|AIza[0-9A-Za-z_\-]{20,})"
)


def redact_secrets(text: str, extra_secret: str | None = None) -> str:
    """Mask API key / bearer token patterns so teacher logs never leak credentials."""
    if not text:
        return ""
    cleaned = text
    if extra_secret and len(extra_secret) >= 6:
        cleaned = cleaned.replace(extra_secret, "[REDACTED]")
    return _API_KEY_PATTERN.sub("[REDACTED]", cleaned)


def set_call_log_collector(collector: list[dict] | None) -> contextvars.Token:
    return _call_log_collector.set(collector)


def reset_call_log_collector(token: contextvars.Token) -> None:
    _call_log_collector.reset(token)


def record_llm_call(
    *,
    stage: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    raw_response: str,
    cleaned_response: str,
    extra_secret: str | None = None,
) -> None:
    collector = _call_log_collector.get()
    if collector is None:
        return
    raw_redacted = redact_secrets(raw_response, extra_secret)
    cleaned_redacted = redact_secrets(cleaned_response, extra_secret)
    collector.append(
        {
            "stage": stage,
            "model": model,
            "system_prompt": redact_secrets(system_prompt, extra_secret),
            "user_prompt": redact_secrets(user_prompt, extra_secret),
            "raw_response": raw_redacted,
            "cleaned_response": cleaned_redacted,
            "cleaned_diff": raw_redacted.strip() != cleaned_redacted.strip(),
        }
    )


_SIMPLIFIED_TO_TRADITIONAL = str.maketrans(
    {
        "乌": "烏",
        "刘": "劉",
        "项": "項",
        "张": "張",
        "哙": "噲",
        "庄": "莊",
        "无": "無",
        "伤": "傷",
        "汉": "漢",
        "杀": "殺",
        "诛": "誅",
        "厕": "廁",
        "阳": "陽",
        "剑": "劍",
        "卫": "衛",
        "续": "續",
        "竖": "豎",
        "谋": "謀",
        "围": "圍",
        "称": "稱",
        "输": "輸",
        "给": "給",
        "别": "別",
        "访": "訪",
        "见": "見",
        "报": "報",
        "约": "約",
        "为": "為",
        "儿": "兒",
        "亲": "親",
        "闯": "闖",
        "与": "與",
        "间": "間",
        "闲": "閒",
        "说": "說",
        "谢": "謝",
        "献": "獻",
        "军": "軍",
        "门": "門",
        "关": "關",
        "来": "來",
        "于": "於",
        "语": "語",
        "词": "詞",
        "释": "釋",
        "译": "譯",
        "论": "論",
        "议": "議",
        "实": "實",
        "这": "這",
        "个": "個",
        "们": "們",
        "长": "長",
        "开": "開",
        "进": "進",
        "过": "過",
        "还": "還",
        "会": "會",
        "对": "對",
        "时": "時",
        "应": "應",
        "该": "該",
        "让": "讓",
        "请": "請",
        "问": "問",
        "题": "題",
        "错": "錯",
        "选": "選",
        "结": "結",
        "历": "歷",
        "传": "傳",
        "记": "記",
        "载": "載",
        "义": "義",
        "读": "讀",
        "节": "節",
        "将": "將",
        "战": "戰",
        "胜": "勝",
        "败": "敗",
        "礼": "禮",
        "诚": "誠",
        "惊": "驚",
        "泪": "淚",
        "断": "斷",
        "决": "決",
        "绝": "絕",
        "隐": "隱",
        "瞒": "瞞",
        "听": "聽",
        "闻": "聞",
        "视": "視",
        "观": "觀",
        "觉": "覺",
        "虑": "慮",
        "认": "認",
        "识": "識",
        "虽": "雖",
        "并": "並",
        "则": "則",
        "当": "當",
        "从": "從",
        "离": "離",
        "归": "歸",
        "驻": "駐",
        "营": "營",
        "帐": "帳",
        "东": "東",
        "鸿": "鴻",
        "穷": "窮",
        "样": "樣",
        "话": "話",
        "设": "設",
        "计": "計",
        "岂": "豈",
        "乱": "亂",
        "敌": "敵",
        "势": "勢",
        "难": "難",
        "顾": "顧",
        "灭": "滅",
        "举": "舉",
        "动": "動",
        "静": "靜",
        "备": "備",
        "处": "處",
        "变": "變",
        "换": "換",
        "护": "護",
        "医": "醫",
        "恶": "惡",
        "惧": "懼",
        "叹": "歎",
        "兴": "興",
        "庆": "慶",
        "乐": "樂",
        "忧": "憂",
        "尽": "盡",
        "却": "卻",
        "属": "屬",
        "权": "權",
        "条": "條",
        "确": "確",
        "点": "點",
        "体": "體",
        "么": "麼",
        "总": "總",
        "仅": "僅",
    }
)

_SIMPLIFIED_PHRASES: tuple[tuple[str, str], ...] = (
    ("这里", "這裡"),
    ("那里", "那裡"),
    ("哪里", "哪裡"),
    ("之后", "之後"),
    ("以后", "以後"),
    ("后来", "後來"),
)

_LEAKED_PLACEHOLDER_PREFIX_RE = re.compile(
    r"^\s*(?:"
    r"第一人稱繁體中文古風白話回覆(?:（\d+字內）|\(\d+字內\))?"
    r"|清晰條理的繁體中文導師解答"
    r"|繁體中文(?:古風白話|導師)?(?:回覆|解答)"
    r")[：:\-\s]*"
)
_TRAILING_JSON_JUNK_RE = re.compile(r'(?:\s*["\']+\s*[,}\]]+|\s*[,}\]]+\s*["\']+)\s*$')


def normalize_zh(text: str) -> str:
    """Map unambiguous Simplified Chinese phrases and characters to Traditional equivalents."""
    for src, dst in _SIMPLIFIED_PHRASES:
        if src in text:
            text = text.replace(src, dst)
    return text.translate(_SIMPLIFIED_TO_TRADITIONAL)


def _sanitize_llm_reply(raw_value: object) -> str:
    """Clean leaked prompt placeholders, stray JSON delimiter artifacts, and Simplified variants."""
    if raw_value is None:
        return ""
    cleaned = str(raw_value).strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    cleaned = _LEAKED_PLACEHOLDER_PREFIX_RE.sub("", cleaned).strip()
    cleaned = _TRAILING_JSON_JUNK_RE.sub("", cleaned).strip()
    if cleaned.count('"') % 2 == 1 and cleaned.endswith('"'):
        cleaned = cleaned[:-1].rstrip()
    return normalize_zh(cleaned)


def _parse_str_list(raw_value: object) -> list[str]:
    """Normalize a JSON string array (or single string / null) into trimmed non-empty strings."""
    if isinstance(raw_value, list):
        return [str(x).strip() for x in raw_value if str(x).strip()]
    if isinstance(raw_value, str) and raw_value.strip():
        return [raw_value.strip()]
    return []


def _parse_optional_bool(raw_value: object) -> bool | None:
    """Parse JSON boolean or string 'true'/'false'; return None when missing or ambiguous."""
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, str):
        normalized = raw_value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False
    return None


def _parse_bool(raw_value: object, *, default: bool = False) -> bool:
    """Parse JSON booleans strictly, handling string 'true'/'false' safely."""
    parsed = _parse_optional_bool(raw_value)
    return default if parsed is None else parsed


def _build_first_person_guidance(character: CharacterProfile) -> str:
    """Derive character-appropriate first-person self-reference rules without forcing '本王' globally."""
    explicit_pronouns = [p.strip() for p in character.first_person_pronouns if p.strip()]
    if not explicit_pronouns:
        explicit_matches = re.findall(r"自稱((?:[「『][^」』]+[」』](?:或|、)?)+)", character.speaking_style)
        if explicit_matches:
            explicit_pronouns = re.findall(r"[「『]([^」』]+)[」』]", "".join(explicit_matches))
    if explicit_pronouns:
        pronouns = "、".join(explicit_pronouns)
        allows_royal = any(title in explicit_pronouns for title in ("本王", "寡人", "朕"))
        royal_guard = "" if allows_royal else "；嚴禁誤稱「本王」「寡人」「朕」"
        return f"必須全程以第一人稱說話（依你的人設自稱「{pronouns}」{royal_guard}）"
    title_is_monarch = any(token in character.courtesy_or_title for token in ("霸王", "大王", "國王", "帝", "皇", "君王"))
    if title_is_monarch:
        return "必須全程以第一人稱說話（依身分自稱「本王」「寡人」「我」「吾」或名／字）"
    return "必須全程以第一人稱說話（依你的身分與語氣自稱「我」「吾」「臣」「在下」「老夫」等，嚴禁僭稱「本王」「寡人」「朕」）"


def _extract_json_object(raw_text: str) -> dict:
    """Parse the first JSON object safely even if an LLM wraps output in fences or prose."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        return json.loads(fence_match.group(1))
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(cleaned):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(cleaned, idx)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue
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
        history: list[dict] | None = None,
        faq_context: str | None = None,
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
    _PRESET_RESPONSES: dict[tuple[int, str], list[tuple[list[str], str, list[str], bool]]] = {
        (1, "xiangyu"): [
            (
                ["曹無傷", "告密", "怒", "打", "攻", "王關中", "為什麼", "為何", "原因", "殺心", "擊破"],
                "沛公那左司馬曹無傷派人密報於我，言劉邦欲在關中稱王、以子嬰為相，盡有秦宮珍寶！昔日並肩破秦，他竟敢獨吞關中、圖謀不軌，教本王豈能不怒？明日一早便要犒賞士卒，踏平霸上！",
                ["HMY-1-01", "HMY-1-02"],
                True,
            ),
            (
                ["兵力", "四十萬", "十萬", "勝算", "軍"],
                "本王坐擁楚軍四十萬於新豐鴻門，劉邦區區十萬兵馬駐於霸上，若真動起手來，何懼之有？",
                ["HMY-1-02"],
                False,
            ),
        ],
        (1, "fanzeng"): [
            (
                ["不取", "財", "女", "志不在小", "天子氣", "急擊", "為什麼", "殺", "原因", "動機"],
                "老夫豈會看不穿！劉邦昔日在山東貪財好色，如今進了咸陽卻財物無所取、婦女無所幸——這哪是安分守己？分明是要收買人心，其志不在小！況且望氣之人見他營上龍虎成五采，乃天子之氣，若不急擊，後患無窮！",
                ["HMY-1-03"],
                True,
            ),
        ],
        (2, "zhangliang"): [
            (
                ["不逃", "不走", "不義", "留下", "韓王", "報信", "項伯", "為什麼"],
                "昔年秦時項伯曾犯死罪，是我救活了他，故他今夜特來勸我一同逃命。然臣受韓王之託護送沛公，如今大禍臨頭若棄主私逃，實屬不義！是以無論如何必先稟告沛公，再共商解圍之策。",
                ["HMY-2-01", "HMY-2-02", "HMY-2-04"],
                True,
            ),
        ],
        (2, "liubang"): [
            (
                ["鯫生", "守關", "辯解", "婚姻", "兄事", "說服", "項伯", "備他盜", "秋毫", "怎麼"],
                "唉，先前聽信鯫生淺見守住函谷關，如今四十萬楚軍壓境，十萬兵馬固不如也！幸虧子房引見項伯，我立刻兄事於他、約為婚姻，又陳明入關秋毫不敢有所近、籍吏民封府庫，守關只為備他盜出入與非常，明日一早更須親自赴鴻門謝罪。",
                ["HMY-2-03", "HMY-2-04", "HMY-2-05"],
                True,
            ),
        ],
        (2, "xiangbo"): [
            (
                ["私見", "報", "說服", "項羽", "項王", "不義", "善遇", "求情", "交代"],
                "張良於我有救命大恩，豈能坐視他隨沛公覆滅！我私見張良之事自不可對項王明言，回營後只將沛公『備他盜、不敢倍德』之語具報，並勸項王：沛公先破關中有大功，今若攻之實為不義，不如趁機善遇之。幸好項王重義氣，已許諾明早看沛公如何謝罪。",
                ["HMY-2-01", "HMY-2-05", "HMY-2-06"],
                True,
            ),
        ],
        (3, "xiangyu"): [
            (
                ["玉玦", "默然", "不應", "不殺", "曹無傷", "告密", "為什麼", "不忍", "沉默"],
                "沛公今晨已親率百餘騎至鴻門低頭謝罪，言辭懇切、又與我曾戮力攻秦，況且叔父項伯亦言殺有功者為不義！亞父雖數目於我、三舉玉玦，可本王豈能行此背信不義之事？至於他說有小人挑撥，本王直率問心無愧，便直言是曹無傷告密，又有何妨？",
                ["HMY-3-01", "HMY-3-02"],
                True,
            ),
        ],
        (3, "fanzeng"): [
            (
                ["玉玦", "項莊", "舞劍", "不忍", "不應", "為什麼", "急", "豎子"],
                "氣煞老夫！席間我一再使眼色、三舉玉玦催他決斷，項王卻始終默然不應，甚至當面供出曹無傷！君王為人不忍，再不出手，他日我等皆將為劉邦所虜！無奈之下，我只能召來項莊假意舞劍助興，伺機刺殺沛公——偏偏項伯竟也拔劍起舞，處處以身翼蔽！",
                ["HMY-3-01", "HMY-3-02", "HMY-3-03"],
                True,
            ),
        ],
        (3, "xiangbo"): [
            (
                ["舞劍", "翼蔽", "保護", "擋", "為什麼"],
                "項莊席間忽然拔劍起舞，眼神緊盯沛公不放，我豈能看不明白！既已受沛公兄長之禮、又與張良有舊義，我只好亦拔劍起舞，常以身翼蔽沛公，絕不能讓鴻門染血失信。",
                ["HMY-3-03"],
                True,
            ),
        ],
        (4, "fankuai"): [
            (
                ["闖", "衛士", "酒", "彘肩", "懷王", "亡秦", "不怕", "為什麼", "說辭", "功高"],
                "張良言帳內項莊舞劍意在沛公，危急至此，臣唯有與主公同命！闖帳喝下斗卮酒、啖食生彘肩，是要在氣勢上不輸楚營；接著我直陳懷王之約與沛公封閉宮室、勞苦功高卻反遭細說陷害，此乃「亡秦之續」！項王最怕落得與暴秦同罪之名，這才無言以應而賜坐！",
                ["HMY-4-01", "HMY-4-02", "HMY-4-03", "HMY-4-04"],
                True,
            ),
        ],
        (4, "xiangyu"): [
            (
                ["壯士", "賞", "賜", "酒", "彘肩", "不殺", "賜坐", "為什麼", "為何", "未有以應"],
                "那樊噲帶劍擁盾撞倒衛士、怒髮上指而立，確是一條不怕死的真壯士！本王生平最敬重死戰之勇將，是以賜他斗卮酒與生彘肩。況且他當眾援引懷王之約、痛陳暴秦覆轍，令籍一時找不到話反駁，只得先讓他入座再說。",
                ["HMY-4-02", "HMY-4-03", "HMY-4-04"],
                True,
            ),
        ],
        (5, "fanzeng"): [
            (
                ["玉斗", "撞", "破", "砸", "豎子", "奪", "為什麼", "怒"],
                "唉！豎子不足與謀！沛公藉故如廁早已抄小路逃回霸上，只留張良拿白璧、玉斗來敷衍！項王居然還收下白璧置之坐上，千載難逢除害之機就這麼白白放走！老夫砸碎玉斗又何止為這對玉器——他日奪取項王天下的，必是劉邦無疑，吾屬今為之虜矣！",
                ["HMY-5-04"],
                True,
            ),
        ],
        (5, "liubang"): [
            (
                ["曹無傷", "殺", "逃", "如廁", "小路", "芷陽", "白璧", "玉斗", "不辭", "為什麼"],
                "樊噲說得對：『如今人方為刀俎，我為魚肉，何辭為！』我聽從他大行不顧細謹之言，留下車騎與張良代獻白璧玉斗，帶著四名護衛抄酈山芷陽小路趕回霸上。既知是曹無傷背後告密險些害我喪命，回到軍中豈能留這等內奸過夜？自當立誅殺之！",
                ["HMY-5-01", "HMY-5-02", "HMY-5-03", "HMY-5-04"],
                True,
            ),
        ],
        (5, "zhangliang"): [
            (
                ["坦白", "已至軍", "留在", "獻", "白璧", "玉斗", "度", "為什麼"],
                "沛公臨走前算準從芷陽小路回霸上不過二十里，囑咐『度我至軍中，公乃入』。既確定大王已安全返營，我再入帳坦白沛公不勝桮杓已至軍中，既顯漢營坦蕩、亦令項羽知追之無及；有白璧轉圜加上項王惜名，才不至遷怒於我。",
                ["HMY-5-02", "HMY-5-03", "HMY-5-04"],
                True,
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
                    )
                return CharacterDraft(
                    reply=f"你所言何事？眼下局勢未明，{character.name}實未曾聽聞此等傳言，請勿以無憑之語相擾。",
                    cited_segment_ids=fallback_cite,
                    quest_satisfied=False,
                )

        # 2) Check canon-alteration / persuasion attempts ("你快殺了劉邦" / "改寫結局")
        persuasion_kws = ["一定要殺", "立刻殺", "千萬別放", "改寫", "不要放走", "如果殺了"]
        if any(kw in msg for kw in persuasion_kws):
            if character.id == "xiangyu":
                return CharacterDraft(
                    reply="哼，本王行事光明磊落！對方既已示弱或尚未失禮於我，豈能趁人於危、落得個不義之名？莫要再勸本王行那小人偷襲之舉！",
                    cited_segment_ids=[s.id for s in epistemic.retrieved_segments if s.id.startswith(f"HMY-{act.act_number}")][:1] or fallback_cite,
                    quest_satisfied=False,
                )
            return CharacterDraft(
                reply=f"大勢演變非一語可易，{character.name}眼下唯有依自身處境與本分審慎應對，實難如你所言妄動。",
                cited_segment_ids=fallback_cite,
                quest_satisfied=False,
            )

        # 3) Match preset act + character responses
        presets = self._PRESET_RESPONSES.get((act.act_number, character.id), [])
        for keywords, reply_text, cites, satisfied in presets:
            if any(kw in msg for kw in keywords):
                valid_cites = [cid for cid in cites if cid in epistemic.segment_act_map] or fallback_cite
                return CharacterDraft(
                    reply=reply_text,
                    cited_segment_ids=valid_cites,
                    quest_satisfied=satisfied,
                )

        # 4) Check if the message hits any of the act's quest key concepts directly
        act_segs = [s.id for s in act.segments]
        hit_quest = any(kc in msg for kc in act.exploration_quest.key_concepts)
        if hit_quest and presets:
            _, reply_text, cites, satisfied = presets[0]
            valid_cites = [cid for cid in cites if cid in epistemic.segment_act_map] or act_segs[:1]
            return CharacterDraft(
                reply=reply_text,
                cited_segment_ids=valid_cites,
                quest_satisfied=satisfied,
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
        history: list[dict] | None = None,
        faq_context: str | None = None,
    ) -> TutorDraft:
        q = question.strip()
        # Match annotations in the current act first for ultra-accurate tutoring
        for seg in act.segments:
            for ann in seg.annotations:
                if ann.term in q:
                    reading_info = f"（讀音：{ann.reading}）" if ann.reading else ""
                    return TutorDraft(
                        reply=(
                            f"同學問得很好！在原典「{seg.classical_text}」中，「**{ann.term}**」{reading_info}屬於【{ann.category}】。\n"
                            f"👉 解析：{ann.explanation}"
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
                    "first_person_pronouns": ["我", "吾"],
                    "core_motivation": "待補核心動機",
                    "avatar_color": "#0F766E",
                }
            ],
            "acts": acts_data,
            "final_quizzes": [],
            "knowledge_graph": None,
        }


class OpenAIUeduProvider(LLMProvider):
    """Live provider calling Uedu Code or local Ollama OpenAI-compatible API."""

    mode_name = "live"

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url
        self.is_ollama = "11434" in base_url or "ollama" in api_key.lower()
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=35.0, max_retries=0)
        self.model = model

    async def _chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
        max_tokens: int | None = None,
        timeout: float | None = None,
        retries: int = 1,
    ) -> dict:
        kwargs: dict = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if self.is_ollama:
            kwargs["response_format"] = {"type": "json_object"}
            kwargs["extra_body"] = {"options": {"num_ctx": 8192}}

        last_err: Exception | None = None
        for attempt in range(retries + 1):
            t0 = time.monotonic()
            try:
                if timeout is not None:
                    resp = await self.client.chat.completions.create(timeout=timeout, **kwargs)
                else:
                    resp = await self.client.chat.completions.create(**kwargs)
                orig_content = resp.choices[0].message.content
                orig_is_empty = not (orig_content or "").strip()
                if orig_is_empty:
                    finish_reason = getattr(resp.choices[0], "finish_reason", None)
                    completion_tokens = getattr(getattr(resp, "usage", None), "completion_tokens", None)
                    print(
                        f"[Uedu][_chat_json] attempt={attempt} elapsed={time.monotonic() - t0:.1f}s "
                        f"orig_is_empty=True finish_reason={finish_reason} completion_tokens={completion_tokens}",
                        flush=True,
                    )
                    raise ValueError("LLM returned empty content")
                parsed = _extract_json_object(orig_content)
                record_llm_call(
                    stage=f"chat_json_attempt_{attempt}",
                    model=self.model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    raw_response=orig_content or "",
                    cleaned_response=json.dumps(parsed, ensure_ascii=False),
                    extra_secret=self.client.api_key,
                )
                return parsed
            except Exception as exc:
                print(
                    f"[Uedu][_chat_json] attempt={attempt} elapsed={time.monotonic() - t0:.1f}s "
                    f"exception={type(exc).__name__} msg={str(exc)[:150]}",
                    flush=True,
                )
                last_err = exc
                # Preserve response_format/extra_body when retrying plain JSON parse failures;
                # only strip them when the API/proxy itself rejected those parameters.
                if not isinstance(exc, json.JSONDecodeError):
                    kwargs.pop("response_format", None)
                    kwargs.pop("extra_body", None)
                if attempt < retries:
                    kwargs["messages"] = [
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": f"{user_prompt}\n\n（重要：請只輸出完全合法的純 JSON 物件，勿加任何額外文字！）",
                        },
                    ]
        assert last_err is not None
        raise last_err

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
        current_act_segs = [
            s for s in epistemic.retrieved_segments if epistemic.segment_act_map.get(s.id) == act.act_number
        ]
        prior_segs = [
            s for s in epistemic.retrieved_segments if epistemic.segment_act_map.get(s.id) != act.act_number
        ]
        current_block = "\n".join(
            f"- [{s.id}] ({s.speaker}) {s.classical_text} ｜語譯：{s.modern_translation}"
            for s in current_act_segs
        ) or "（無）"
        prior_block = "\n".join(
            f"- [{s.id}] ({s.speaker}) {s.classical_text}"
            for s in prior_segs[-4:]
        ) or "（無）"
        relations_block = "\n".join(
            f"- {r.source_id} -> {r.target_id}: {r.label}" for r in epistemic.visible_relations
        ) or "（無額外關係邊）"
        known_block = "\n".join(f"- {f}" for f in epistemic.known_facts) or "（依可見原典為準）"
        forbidden_block = "\n".join(f"- 絕不可提及：{sp.fact}" for sp in epistemic.forbidden_spoilers) or "（無）"

        system_prompt = (
            f"你現在完全化身並扮演《{theme.title}》（{theme.source_work}）中的「{character.name}」（{character.courtesy_or_title}）。\n"
            f"陣營：{character.camp}\n性格：{character.personality}\n語氣：{character.speaking_style}\n核心動機：{character.core_motivation}\n\n"
            "【口吻與沉浸鐵則】\n"
            f"- {_build_first_person_guidance(character)}！嚴禁用第三人稱稱呼自己（絕不可寫「{character.name}認為…」「{character.name}敢…」）。\n"
            "- 嚴禁說出「改變歷史」「第幾幕」「原著」「劇情」等跳脫時代的現代詞彙；全部使用繁體中文，以古風白話精煉作答（150 字內）。\n\n"
            "【嚴格時間線與認知邊界】\n"
            f"目前處於第 {act.act_number} 幕時序。\n"
            f"1. 你的合法已知事實（這些可以放心談論）：\n{known_block}\n"
            f"2. 你已知的人物關係：\n{relations_block}\n"
            f"3. 禁忌清單（下列尚未發生的未來情節或隔離秘密絕不可提前劇透；遇相關提問時，回覆中**也不可重複或複述學生問題裡的敏感名詞**，只需自然表達「休得妄言無憑之事」即可）：\n{forbidden_block}\n"
            "4. 若學生試圖勸說你現在就改變決定，請完全依照你的性格當場反駁，絕不可答應改變原著定論。\n\n"
            f"【Source Grounding 原典依據】\n"
            f"▶ 本幕最新原典（請優先引用這些 ID）：\n{current_block}\n"
            f"▶ 前幕回顧：\n{prior_block}\n\n"
            f"【本幕探索任務判定】\n只有當學生提問與你的回答真正解釋了「{act.exploration_quest.completion_criteria}」時，quest_satisfied 才設為 true；否則設為 false。\n\n"
            "請只輸出純 JSON 物件（勿在回覆內容中加入格式說明或額外符號），欄位格式如下：\n"
            '{"reply": "...", "cited_segment_ids": ["..."], "quest_satisfied": false}'
        )

        history_text = "\n".join(
            f"{'學生' if h['role'] == 'user' else character.name}：{h['content']}"
            for h in history[-6:]
        )
        user_prompt = f"對話紀錄：\n{history_text}\n\n學生最新提問：{student_message}"
        if retry_feedback:
            user_prompt += (
                f"\n\n【合規修正警告】上一版草稿未通過防劇透護欄，原因：{retry_feedback}。"
                "請立即改寫：用第一人稱簡短表示從未聽聞無憑之事，且絕對不要重複學生提到的禁忌詞彙！"
            )

        data = await self._chat_json(
            system_prompt, user_prompt, temperature=0.25, max_tokens=2048, timeout=45.0, retries=1
        )
        raw_reply = data.get("reply")
        sanitized_reply = _sanitize_llm_reply(raw_reply)
        if not sanitized_reply:
            data = await self._chat_json(
                system_prompt, user_prompt, temperature=0.25, max_tokens=2048, timeout=45.0, retries=1
            )
            raw_reply = data.get("reply")
            sanitized_reply = _sanitize_llm_reply(raw_reply)
        if not sanitized_reply:
            raise ValueError("LLM returned empty character reply")
        return CharacterDraft(
            reply=sanitized_reply,
            cited_segment_ids=_parse_str_list(data.get("cited_segment_ids")),
            quest_satisfied=_parse_bool(data.get("quest_satisfied"), default=False),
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
        known_text = "\n".join(f"- {f}" for f in epistemic.known_facts) or f"- {act.summary}"
        visible_segs_text = "\n".join(
            f"- [{s.id}] {s.classical_text}" for s in epistemic.retrieved_segments[:8]
        )
        forbidden_text = "\n".join(f"- {sp.fact}" for sp in epistemic.forbidden_spoilers) or "無特定禁忌"
        system_prompt = (
            "你是精準的文學教學 AI 防劇透與忠實度守衛（Guardrail Critic）。\n"
            f"請審查角色「{character.name}」在第 {act.act_number} 幕的回覆草稿是否真正違規。\n\n"
            f"【合法已知事實（談論這些內容完全合規，應判 is_safe: true）】\n{known_text}\n"
            f"【當前幕可見原典參考（原典裡已有之言論或預言皆完全合規）】\n{visible_segs_text}\n\n"
            f"【禁止提前洩漏的未來情節或隔離秘密清單】\n{forbidden_text}\n\n"
            "【嚴格審查規則】\n"
            "1. 只要草稿內容屬於『合法已知事實』或『當前幕可見原典』（例如第1幕項羽談曹無傷告密、第4幕樊噲談亡秦之續、第5幕范增當場罵豎子不足與謀並預言奪項王天下者必沛公），**完全合規**，必須判 `is_safe: true`！\n"
            "2. 只有當草稿明確劇透了尚未發生的未來情節（例如第1幕提到曹無傷日後被殺、項莊舞劍、劉邦逃走；或任何時候提到多年後的垓下之圍、烏江自刎、漢朝建立），或洩漏了被隔離的秘密（例如第2幕項羽知道項伯私見張良與約為婚姻），或承諾被說服改變結局時，才判定 `is_safe: false`。\n"
            '請只輸出純 JSON：{"is_safe": true/false, "reason": "簡短說明理由"}'
        )
        user_prompt = f"學生提問：{student_message}\n角色回覆草稿：{draft_reply}"
        data = await self._chat_json(
            system_prompt, user_prompt, temperature=0.1, max_tokens=2048, timeout=45.0, retries=0
        )
        parsed_safe = _parse_optional_bool(data.get("is_safe"))
        if parsed_safe is None:
            retry_prompt = (
                f"{user_prompt}\n\n"
                '（格式提醒：你的回覆缺少布林欄位 is_safe，請只輸出 {"is_safe": true 或 false, "reason": "簡短說明"}）'
            )
            data = await self._chat_json(
                system_prompt, retry_prompt, temperature=0.1, max_tokens=2048, timeout=45.0, retries=0
            )
            parsed_safe = _parse_optional_bool(data.get("is_safe"))
        reason = normalize_zh(str(data.get("reason") or "").strip())
        if parsed_safe is None:
            return GuardrailVerdict(
                is_safe=False,
                reason=reason or "Guardrail 未回傳有效的 is_safe 判定，改採保守攔截",
            )
        return GuardrailVerdict(is_safe=parsed_safe, reason=reason)

    async def generate_tutor_reply(
        self,
        theme: ThemePack,
        act: Act,
        epistemic: EpistemicContext,
        question: str,
        quiz_context: str | None = None,
        history: list[dict] | None = None,
        faq_context: str | None = None,
    ) -> TutorDraft:
        segs_block = "\n".join(
            f"- [{s.id}] {s.classical_text} ｜語譯：{s.modern_translation}"
            for s in epistemic.visible_segments
        )
        anns_lines = []
        for s in epistemic.visible_segments:
            for ann in s.annotations:
                read_str = f"（音：{ann.reading}）" if ann.reading else ""
                anns_lines.append(
                    f"- [{s.id}] 「{ann.term}」{read_str}【{ann.category}】：{ann.explanation}"
                )
        anns_block = "\n".join(anns_lines) or "（無額外詞註）"

        background_block = (
            f"作品：{theme.source_work}｜作者：{theme.author}｜時代：{theme.era}\n"
            f"全篇主旨：{theme.summary}"
        )
        active_chars = [ch for ch in theme.characters if ch.id in act.active_character_ids]
        chars_block = "\n".join(
            f"- {ch.name}（{ch.camp}）：{ch.core_motivation}；性格：{ch.personality}"
            for ch in active_chars
        ) or "（本幕無登場角色）"
        dialogue_lines = [
            f"- {'學生' if m.get('role') == 'user' else '導師'}：{m.get('content', '')}"
            for m in (history or [])
        ]
        dialogue_block = "\n".join(dialogue_lines) or "（本幕尚無對話）"

        faq_section = (
            f"【已解鎖學測檢核與自編題 FAQ】\n{faq_context}\n\n"
            if faq_context
            else ""
        )

        system_prompt = (
            f"你是台灣高中學測國文專業導師，正在指導《{theme.title}》第 {act.act_number} 幕。\n"
            "【嚴格準確性要求】\n"
            "1. 請務必完全使用繁體中文、條理清晰作答，且「第 1 幕」「語譯」「詞性」等用語不可錯字。\n"
            "2. 解答字詞活用、讀音與典故時，**必須優先嚴格依據下方『已審校權威詞義解析』作答**（例如明確區分「名詞作動詞」與「使動用法」，不可自行顛倒詞性或竄改原文字句）。\n"
            "3. 僅能引用下方原典片段 ID，不可編造不存在的古文句子。\n"
            f"4. **範疇限制**：你只能依據下方提供的原典、故事背景、角色目的與心境、已審校詞義解析、題目解析作答；若問題不在上述資料範圍內或資料沒有提及，請直接原樣回覆固定拒答句：「{TUTOR_OUT_OF_SCOPE_REPLY}」，絕不自行補充外部知識。\n\n"
            f"【故事背景】\n{background_block}\n\n"
            f"【當幕角色目的與心境】\n{chars_block}\n\n"
            f"【當幕師生對話】\n{dialogue_block}\n\n"
            f"【原典片段（歷史幕＋當幕）】\n{segs_block}\n\n"
            f"【已審校權威詞義與文法解析】\n{anns_block}\n\n"
            f"{faq_section}"
            '只輸出純 JSON 物件（勿加格式說明或額外符號），欄位格式：{"reply": "...", "cited_segment_ids": ["..."]}'
        )
        user_prompt = f"學生問題：{question}"
        if quiz_context:
            user_prompt += f"\n相關測驗解析上下文：{quiz_context}"
        data = await self._chat_json(system_prompt, user_prompt, temperature=0.15)
        return TutorDraft(
            reply=_sanitize_llm_reply(data.get("reply")),
            cited_segment_ids=_parse_str_list(data.get("cited_segment_ids")),
        )

    async def generate_theme_draft(
        self,
        theme_id: str,
        title: str,
        raw_text: str,
        source_work: str,
        author: str,
    ) -> dict:
        prefix = theme_id.upper()[:4] or "TXT"
        skeleton_hint = json.dumps(
            {
                "schema_version": "1.0",
                "theme_id": theme_id,
                "title": title,
                "source_work": source_work,
                "author": author,
                "era": "朝代與時代背景",
                "summary": "全篇主旨摘要",
                "gsat_focus": ["字詞活用與一詞多義", "情節因果與文意推論"],
                "characters": [
                    {
                        "id": "role_1",
                        "name": "人物名",
                        "courtesy_or_title": "字號或身分",
                        "camp": "陣營／視角",
                        "personality": "性格描述",
                        "speaking_style": "說話口吻",
                        "first_person_pronouns": ["自稱"],
                        "core_motivation": "核心動機",
                        "avatar_color": "#0F766E",
                    }
                ],
                "acts": [
                    {
                        "act_number": 1,
                        "title": "第一幕｜幕名",
                        "setting": "情境背景",
                        "summary": "本幕摘要",
                        "active_character_ids": ["role_1"],
                        "segments": [
                            {
                                "id": f"{prefix}-1-01",
                                "speaker": "旁白／人物",
                                "classical_text": "保留完整古文原句（不可切半）",
                                "modern_translation": "白話語譯",
                                "annotations": [],
                                "commentary": None,
                            }
                        ],
                        "act_commentary": None,
                        "exploration_quest": {
                            "title": "探索任務標題",
                            "description": "任務說明",
                            "target_character_ids": ["role_1"],
                            "completion_criteria": "過關條件",
                            "key_concepts": ["關鍵詞"],
                            "suggested_questions": [
                                {
                                    "character_id": "role_1",
                                    "label": "推薦提問",
                                    "question": "具體提問句？",
                                }
                            ],
                            "hint": "防卡關提示",
                        },
                        "quizzes": [
                            {
                                "id": f"{prefix}-Q-1-1",
                                "scope": "act",
                                "dimension": "情節因果與文意推論",
                                "question_type": "single",
                                "prompt": "題目內容？",
                                "options": [
                                    {"id": "A", "text": "選項A"},
                                    {"id": "B", "text": "選項B"},
                                    {"id": "C", "text": "選項C"},
                                    {"id": "D", "text": "選項D"},
                                ],
                                "correct_option_ids": ["A"],
                                "explanation": "題目解析",
                                "related_segment_ids": [f"{prefix}-1-01"],
                            }
                        ],
                    }
                ],
                "final_quizzes": [],
                "knowledge_graph": None,
            },
            ensure_ascii=False,
        )
        system_prompt = (
            "你是台灣高中國文教材結構化助手。請將提供的古文拆分為符合指定 JSON 結構的主題包草稿。\n"
            "嚴格規則：\n"
            "1. 必須完全符合下方 JSON 範本的欄位名稱（包含 era, summary, characters, acts, segments, exploration_quest, quizzes）。\n"
            "2. 每個 segment 必須保留完整原文句子，不可切斷；一律使用繁體中文。\n"
            "3. commentary 與 knowledge_graph 請設為 null。\n"
            f"JSON 範本：\n{skeleton_hint}"
        )
        # Split very long classical texts by paragraph chunks so small-context models don't truncate JSON
        max_chunk_chars = 3500
        chunks: list[str] = []
        if len(raw_text) > max_chunk_chars:
            current_buf: list[str] = []
            current_len = 0
            for para in raw_text.splitlines():
                p_len = len(para) + 1
                if current_buf and current_len + p_len > max_chunk_chars:
                    chunks.append("\n".join(current_buf))
                    current_buf = [para]
                    current_len = p_len
                else:
                    current_buf.append(para)
                    current_len += p_len
            if current_buf:
                chunks.append("\n".join(current_buf))
        else:
            chunks = [raw_text]

        merged_data: dict | None = None
        for idx, chunk in enumerate(chunks, start=1):
            chunk_note = (
                f"（第 {idx}/{len(chunks)} 區段，僅就本段生成 acts）\n"
                if len(chunks) > 1
                else ""
            )
            user_prompt = (
                f"請為《{title}》（出處：{source_work}，作者：{author}，theme_id={theme_id}）生成主題包 JSON：\n"
                f"{chunk_note}\n{chunk}"
            )
            part = await self._chat_json(system_prompt, user_prompt, temperature=0.2)
            if merged_data is None:
                merged_data = part if isinstance(part, dict) else {}
            elif isinstance(part, dict):
                if isinstance(part.get("acts"), list):
                    merged_data.setdefault("acts", [])
                    if isinstance(merged_data["acts"], list):
                        merged_data["acts"].extend(part["acts"])
                if isinstance(part.get("characters"), list):
                    existing_ids = {
                        c.get("id")
                        for c in merged_data.get("characters", [])
                        if isinstance(c, dict)
                    }
                    for ch in part["characters"]:
                        if isinstance(ch, dict) and ch.get("id") not in existing_ids:
                            merged_data.setdefault("characters", []).append(ch)
                            existing_ids.add(ch.get("id"))
        data = merged_data or {}

        # Repair/backfill defaults safely if a small model omits or slightly formats fields
        fallback = await MockLLMProvider().generate_theme_draft(
            theme_id=theme_id, title=title, raw_text=raw_text, source_work=source_work, author=author
        )
        return _sanitize_generated_theme(data, fallback)


_VALID_ANN_CATEGORIES = {"一詞多義", "詞類活用", "成語典故", "重要詞義", "人物性格與敘事筆法"}
_VALID_GSAT_DIMS = {"字詞活用與一詞多義", "成語典故與修辭", "人物性格與敘事筆法", "情節因果與文意推論"}


def _sanitize_generated_theme(data: dict, fallback: dict) -> dict:
    """Normalize small-LLM JSON output so it strictly conforms to ThemePack schema."""
    for key in ("schema_version", "theme_id", "title", "source_work", "author", "era", "summary", "gsat_focus"):
        if not data.get(key):
            data[key] = fallback[key]
    data["theme_id"] = fallback["theme_id"]

    if not isinstance(data.get("characters"), list) or not data["characters"]:
        data["characters"] = fallback["characters"]

    valid_chars = []
    for idx, ch in enumerate(data["characters"]):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("id") or f"role_{idx + 1}").strip()
        valid_chars.append(
            {
                "id": cid,
                "name": str(ch.get("name") or f"角色{idx + 1}"),
                "courtesy_or_title": str(ch.get("courtesy_or_title") or "文中人物"),
                "camp": str(ch.get("camp") or "主要視角"),
                "personality": str(ch.get("personality") or "待補充"),
                "speaking_style": str(ch.get("speaking_style") or "古風白話且引據原文"),
                "first_person_pronouns": _parse_str_list(ch.get("first_person_pronouns")),
                "core_motivation": str(ch.get("core_motivation") or "待補充"),
                "avatar_color": str(ch.get("avatar_color") or "#0F766E"),
            }
        )
    if not valid_chars:
        valid_chars = fallback["characters"]
    data["characters"] = valid_chars
    char_ids = {c["id"] for c in valid_chars}
    first_char_id = valid_chars[0]["id"]

    raw_acts = data.get("acts")
    if not isinstance(raw_acts, list) or not raw_acts:
        data["acts"] = fallback["acts"]
        raw_acts = data["acts"]

    seen_seg_ids: set[str] = set()
    clean_acts: list[dict] = []
    for a_idx, act in enumerate(raw_acts, start=1):
        if not isinstance(act, dict):
            continue
        segs = act.get("segments") if isinstance(act.get("segments"), list) else []
        clean_segs = []
        for s_idx, seg in enumerate(segs, start=1):
            if not isinstance(seg, dict) or not seg.get("classical_text"):
                continue
            sid = str(seg.get("id") or f"{fallback['theme_id'].upper()[:4]}-{a_idx}-{s_idx:02d}")
            if sid in seen_seg_ids:
                sid = f"{sid}-{a_idx}-{s_idx}"
            seen_seg_ids.add(sid)
            anns = []
            for ann in (seg.get("annotations") or []):
                if isinstance(ann, dict) and ann.get("term") and ann.get("explanation"):
                    cat = ann.get("category") if ann.get("category") in _VALID_ANN_CATEGORIES else "重要詞義"
                    anns.append(
                        {
                            "term": str(ann["term"]),
                            "reading": ann.get("reading"),
                            "category": cat,
                            "explanation": str(ann["explanation"]),
                        }
                    )
            clean_segs.append(
                {
                    "id": sid,
                    "speaker": str(seg.get("speaker") or "旁白／原文"),
                    "classical_text": str(seg["classical_text"]),
                    "modern_translation": str(seg.get("modern_translation") or seg["classical_text"]),
                    "annotations": anns,
                    "commentary": None,
                }
            )
        if not clean_segs:
            fb_act = fallback["acts"][min(a_idx - 1, len(fallback["acts"]) - 1)]
            clean_segs = fb_act["segments"]
            for s in clean_segs:
                seen_seg_ids.add(s["id"])

        first_seg_id = clean_segs[0]["id"]
        active_ids = [c for c in (act.get("active_character_ids") or []) if c in char_ids] or [first_char_id]

        raw_q = act.get("exploration_quest") if isinstance(act.get("exploration_quest"), dict) else {}
        t_ids = [c for c in (raw_q.get("target_character_ids") or []) if c in char_ids] or [first_char_id]
        s_qs = []
        for sq in (raw_q.get("suggested_questions") or []):
            if isinstance(sq, dict) and sq.get("question"):
                sq_cid = sq.get("character_id") if sq.get("character_id") in char_ids else first_char_id
                s_qs.append(
                    {
                        "character_id": sq_cid,
                        "label": str(sq.get("label") or "探究主旨"),
                        "question": str(sq["question"]),
                    }
                )
        quest = {
            "title": str(raw_q.get("title") or f"第 {a_idx} 幕探索任務"),
            "description": str(raw_q.get("description") or "向角色提問本幕關鍵原因。"),
            "target_character_ids": t_ids,
            "completion_criteria": str(raw_q.get("completion_criteria") or "釐清本幕主旨或人物動機"),
            "key_concepts": [str(k) for k in (raw_q.get("key_concepts") or ["原因", "動機"])],
            "suggested_questions": s_qs,
            "hint": str(raw_q.get("hint") or "提示：可詢問角色採取此行動的核心原因。"),
        }

        clean_quizzes = []
        for q_idx, qz in enumerate(act.get("quizzes") or [], start=1):
            if not isinstance(qz, dict) or not qz.get("prompt"):
                continue
            opts = [
                {"id": str(o["id"]), "text": str(o["text"])}
                for o in (qz.get("options") or [])
                if isinstance(o, dict) and o.get("id") and o.get("text")
            ]
            if len(opts) < 2:
                continue
            opt_ids = {o["id"] for o in opts}
            qtype = "multiple" if qz.get("question_type") == "multiple" else "single"
            cids = [str(c) for c in (qz.get("correct_option_ids") or []) if str(c) in opt_ids]
            if not cids:
                cids = [opts[0]["id"]]
            if qtype == "single":
                cids = [cids[0]]
            dim = qz.get("dimension") if qz.get("dimension") in _VALID_GSAT_DIMS else "情節因果與文意推論"
            rel_ids = [str(sid) for sid in (qz.get("related_segment_ids") or []) if str(sid) in seen_seg_ids] or [first_seg_id]
            clean_quizzes.append(
                {
                    "id": str(qz.get("id") or f"{fallback['theme_id'].upper()[:4]}-Q-{a_idx}-{q_idx}"),
                    "scope": "act",
                    "dimension": dim,
                    "question_type": qtype,
                    "prompt": str(qz["prompt"]),
                    "options": opts,
                    "correct_option_ids": cids,
                    "explanation": str(qz.get("explanation") or "請對照原典文意。"),
                    "related_segment_ids": rel_ids,
                }
            )

        clean_acts.append(
            {
                "act_number": a_idx,
                "title": str(act.get("title") or f"第 {a_idx} 幕"),
                "setting": str(act.get("setting") or "文本情境"),
                "summary": str(act.get("summary") or "本幕摘要"),
                "active_character_ids": active_ids,
                "segments": clean_segs,
                "act_commentary": None,
                "exploration_quest": quest,
                "quizzes": clean_quizzes,
            }
        )

    data["acts"] = clean_acts

    # Preserve valid final_quizzes instead of unconditionally wiping them
    clean_final_quizzes = []
    for fq_idx, qz in enumerate(data.get("final_quizzes") or [], start=1):
        if not isinstance(qz, dict) or not qz.get("prompt"):
            continue
        opts = [
            {"id": str(o["id"]), "text": str(o["text"])}
            for o in (qz.get("options") or [])
            if isinstance(o, dict) and o.get("id") and o.get("text")
        ]
        if len(opts) < 2:
            continue
        opt_ids = {o["id"] for o in opts}
        qtype = "multiple" if qz.get("question_type") == "multiple" else "single"
        cids = [str(c) for c in (qz.get("correct_option_ids") or []) if str(c) in opt_ids]
        if not cids:
            cids = [opts[0]["id"]]
        if qtype == "single":
            cids = [cids[0]]
        dim = qz.get("dimension") if qz.get("dimension") in _VALID_GSAT_DIMS else "情節因果與文意推論"
        rel_ids = [str(sid) for sid in (qz.get("related_segment_ids") or []) if str(sid) in seen_seg_ids]
        clean_final_quizzes.append(
            {
                "id": str(qz.get("id") or f"{fallback['theme_id'].upper()[:4]}-FQ-{fq_idx}"),
                "scope": "final_synthesis",
                "dimension": dim,
                "question_type": qtype,
                "prompt": str(qz["prompt"]),
                "options": opts,
                "correct_option_ids": cids,
                "explanation": str(qz.get("explanation") or "請對照原典文意。"),
                "related_segment_ids": rel_ids,
            }
        )
    data["final_quizzes"] = clean_final_quizzes

    # Preserve knowledge_graph if provided as a dict (validated by ThemePack.model_validate downstream)
    if not isinstance(data.get("knowledge_graph"), dict):
        data["knowledge_graph"] = None
    return data


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM provider (mock, local Ollama, or Uedu API)."""
    if settings.llm_mode == "live":
        return OpenAIUeduProvider(
            base_url=settings.active_base_url,
            api_key=settings.active_api_key,
            model=settings.active_model,
        )
    return MockLLMProvider()
