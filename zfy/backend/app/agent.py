"""售前智能导购 Agent。

流程：解析用户需求（预算/尺寸/用途/系列）→ 合并会话槽位 → 商品库检索打分 →
调用 DeepSeek 生成回复与推荐理由（无 key 或调用失败时走本地规则模板）。
"""

import logging
import re
import threading
from dataclasses import dataclass, field
from typing import Optional

from . import config, kb
from .schemas import ChatRequest, ChatResponse, Recommendation

logger = logging.getLogger(__name__)

SERIES_PATTERNS: list[tuple[str, list[str]]] = [
    ("s_pro", ["s pro", "spro", "s pro mini"]),
    ("s", ["s mini", "s系列", "小米电视s", "小米电视 s"]),
    (
        "x",
        ["redmi x", "redmi电视x", "redmi 电视 x", "红米x", "红米 x", "redmi电视 x", "红米电视x", "红米电视 x", "红米 电视 x"],
    ),
    ("a_pro", ["a pro", "apro"]),
    ("a", ["redmi a", "redmi a系列", "红米a", "a系列", "redmi 智能电视 a", "redmi电视a"]),
    ("max", ["max"]),
]

USAGE_KEYWORDS: dict[str, list[str]] = {
    "游戏": ["游戏", "主机", "ps5", "ps4", "xbox", "switch", "电竞", "竞技", "高刷", "打游戏"],
    "观影": ["观影", "电影", "追剧", "看剧", "看球", "体育", "影院", "看片", "综艺", "电视剧"],
    "小空间": ["卧室", "租房", "出租", "小户型", "小房间", "宿舍", "次卧", "书房"],
    "性价比": ["性价比", "便宜", "预算有限", "实惠", "省钱", "划算"],
    "画质": ["画质", "发烧", "旗舰", "低反", "抗反光", "分区", "hdr", "亮度", "白天", "反光"],
    "巨幕": ["巨幕", "大屏", "大客厅", "大平层", "98寸", "98英寸", "100寸", "100英寸", "85寸", "85英寸"],
    "老人小孩": ["老人", "长辈", "孩子", "小孩", "网课", "备用"],
}

USAGE_TO_BEST_FOR: dict[str, list[str]] = {
    "游戏": ["游戏", "主机"],
    "观影": ["观影", "影音", "影院"],
    "小空间": ["卧室", "小客厅", "出租屋", "小户型"],
    "性价比": ["性价比", "预算有限"],
    "画质": ["影音发烧", "发烧"],
    "巨幕": ["巨幕", "大客厅", "大平层"],
    "老人小孩": ["老人", "备用机", "日常"],
}

KNOWLEDGE_WORDS = ["区别", "是什么", "原理", "值得", "好不好", "寿命", "烧屏", "怎么选", "选哪个", "哪个好"]
COMPARE_WORDS = ["对比", "比较", "哪个好", "哪个更", "区别", "选哪个", "怎么选", "vs", "还是"]
RESET_WORDS = ["重新选", "重新推荐", "换个需求", "重来", "清空"]


@dataclass
class SlotState:
    budget: Optional[int] = None
    size: Optional[int] = None
    usages: list[str] = field(default_factory=list)
    series: list[str] = field(default_factory=list)
    last_ids: list[str] = field(default_factory=list)


_SESSIONS: dict[str, SlotState] = {}
_LOCK = threading.Lock()
MAX_SESSIONS = 2000


def _get_state(session_id: str) -> SlotState:
    """按 session_id 取会话槽位；访问即刷新到队尾，超上限时淘汰最久未使用的会话。"""
    with _LOCK:
        state = _SESSIONS.pop(session_id, None)
        if state is None:
            if len(_SESSIONS) >= MAX_SESSIONS:
                _SESSIONS.pop(next(iter(_SESSIONS)))
            state = SlotState()
        _SESSIONS[session_id] = state
        return state


def _extract_sizes(text: str) -> list[int]:
    return [int(x) for x in re.findall(r"(\d{2,3})\s*(?:英寸|寸|吋|\")", text)]


def _extract_budget(text: str) -> Optional[int]:
    candidates: list[int] = []

    def add(value: int) -> None:
        # 过滤 "2026 款" 这类年份，除非明确带「元/块」
        if 2015 <= value <= 2030 and not re.search(rf"{value}\s*(?:元|块)", text):
            return
        candidates.append(value)

    for m in re.findall(r"(\d+(?:\.\d+)?)\s*[千kK]\s*(?:元|块|左右|以内)?", text):
        add(int(float(m) * 1000))
    for m in re.findall(r"(\d{3,6})\s*(?:元|块)", text):
        add(int(m))
    for m in re.findall(r"(?:预算|价位|价格|不超过|最多|以内|以下)\D{0,6}(\d{3,6})", text):
        add(int(m))
    for m in re.findall(r"(\d{3,6})\s*(?:左右|上下)", text):
        add(int(m))
    for lo, hi in re.findall(r"(\d{3,6})\s*[-~～到至]\s*(\d{3,6})(?!\s*(?:英寸|寸|吋))", text):
        if int(hi) >= 500:  # 排除 "55-65寸" 这类尺寸区间
            add(int(hi))
    if not candidates:
        return None
    return max(candidates)


def _extract_series(text: str) -> list[str]:
    tl = text.lower()
    found: list[str] = []
    for key, patterns in SERIES_PATTERNS:
        if any(p in tl for p in patterns):
            found.append(key)
    # "a" 系列容易误匹配到 a pro，做一次去重收敛
    if "a_pro" in found and "a" in found:
        found.remove("a")
    return found


def _extract_usages(text: str) -> list[str]:
    tl = text.lower()
    return [u for u, kws in USAGE_KEYWORDS.items() if any(k in tl for k in kws)]


def parse_slots(text: str) -> dict:
    sizes = _extract_sizes(text)
    return {
        "sizes": sizes,
        "budget": _extract_budget(text),
        "series": _extract_series(text),
        "usages": _extract_usages(text),
    }


def _series_key(product: dict) -> str:
    s = product["series"].lower()
    if "s pro" in s:
        return "s_pro"
    if "s mini" in s:
        return "s"
    if " x " in s:
        return "x"
    if "a pro" in s:
        return "a_pro"
    if "max" in s:
        return "max"
    if " a " in s or "a 20" in s:
        return "a"
    return "other"


def _update_state(session_id: str, text: str) -> tuple[SlotState, dict]:
    parsed = parse_slots(text)
    state = _get_state(session_id)
    if any(w in text for w in RESET_WORDS):
        state.budget = None
        state.size = None
        state.usages = []
        state.series = []
        state.last_ids = []

    if parsed["budget"]:
        state.budget = parsed["budget"]
    if parsed["sizes"]:
        state.size = parsed["sizes"][-1]
    for u in parsed["usages"]:
        if u not in state.usages:
            state.usages.append(u)
    for s in parsed["series"]:
        if s not in state.series:
            state.series.append(s)
    return state, parsed


def _score(product: dict, state: SlotState) -> float:
    score = 0.0
    if state.size:
        diff = abs(product["size"] - state.size)
        score += 50 - diff * 5
    if state.budget:
        price = product["price"]
        low = product.get("price_low") or 10**9
        if price <= state.budget:
            score += 35
        elif low <= state.budget:
            score += 18
        else:
            score -= (price - state.budget) / 80
    for usage in state.usages:
        best_for = product.get("best_for", [])
        if any(any(k in bf for k in USAGE_TO_BEST_FOR.get(usage, [])) for bf in best_for):
            score += 12
    if "性价比" in state.usages:
        score -= product["price"] / 1500
    if "画质" in state.usages and product.get("zones"):
        score += min(product["zones"], 3000) / 400
    return score


def _select_candidates(state: SlotState, limit: int = 8) -> list[dict]:
    items = kb.load_products()
    if state.series:
        matched = [p for p in items if _series_key(p) in state.series]
        if matched:
            items = matched
    if state.size:
        exact = [p for p in items if p["size"] == state.size]
        if exact:
            items = exact
        else:
            items = sorted(items, key=lambda p: abs(p["size"] - state.size))[:10]
    if state.budget:
        under = [p for p in items if p["price"] <= state.budget]
        if not under:
            under = [p for p in items if (p.get("price_low") or 10**9) <= state.budget]
        if under:
            items = under
    ranked = sorted(items, key=lambda p: _score(p, state), reverse=True)
    return ranked[:limit]


def _resolve_products(text: str) -> list[dict]:
    tl = text.lower()
    found: list[dict] = []
    for p in kb.load_products():
        if p["id"].lower() in tl or p["model"].lower() in tl:
            found.append(p)
    if found:
        return found
    sizes = _extract_sizes(text)
    series = _extract_series(text)
    if sizes and series:
        for s in sizes:
            matches = [p for p in kb.load_products() if p["size"] == s and _series_key(p) in series]
            if matches:
                found.append(matches[0])
        if found:
            return found
    if len(sizes) >= 2 and not series:
        # 未指定系列时，用同一系列同尺寸对比（优先 S Mini LED 2026 / REDMI X 2026）
        preferred = ["小米电视 S Mini LED 2026", "REDMI 电视 X 2026", "小米电视 S Pro Mini LED 2026"]
        for fam in preferred:
            group = [p for p in kb.load_products() if p["series"] == fam and p["size"] in sizes]
            got = []
            for s in sizes:
                hit = next((g for g in group if g["size"] == s), None)
                if hit:
                    got.append(hit)
            if len(got) >= 2:
                return got
    return []


def _summarize_state(state: SlotState) -> str:
    parts = []
    if state.budget:
        parts.append(f"预算约 {state.budget} 元以内")
    if state.size:
        parts.append(f"偏好 {state.size} 英寸")
    if state.usages:
        parts.append("用途/偏好：" + "、".join(state.usages))
    if state.series:
        parts.append("关注系列：" + "、".join(state.series))
    return "；".join(parts) if parts else "暂未提供明确条件"


def _make_recommendation(p: dict, reason: str = "") -> Recommendation:
    if not reason:
        reason = f"适合{'、'.join(p.get('best_for', [])[:3])}"
        if p.get("highlights"):
            reason += f"；{p['highlights'][0]}"
    tags = [t for t in [p.get("panel"), f"{p['zones']}区分区" if p.get("zones") else None, p.get("memory")] if t]
    return Recommendation(
        id=p["id"],
        series=p["series"],
        model=p["model"],
        size=p["size"],
        price=p["price"],
        price_low=p.get("price_low"),
        tags=tags,
        reason=reason,
    )


def _sources_for(products: list[dict]) -> list[str]:
    seen: list[str] = []
    for p in products:
        src = p.get("source")
        if src and src not in seen:
            seen.append(src)
    return seen[:3]


def _clarify_response(state: SlotState, session_id: str) -> ChatResponse:
    answer = (
        "为了帮你挑到合适的机型，我先了解 3 个关键点：\n"
        "1）预算大概多少？\n"
        "2）电视主要放客厅还是卧室、大概 2～3 米观看距离？\n"
        "3）主要用途是看电影/追剧，还是接游戏主机？\n"
        "也可以直接说「预算 3000 元，55 寸，主要看电影」，我马上给你推荐。"
    )
    return ChatResponse(answer=answer, session_id=session_id)


def _rule_reply(state: SlotState, candidates: list[dict], session_id: str) -> ChatResponse:
    if not candidates:
        answer = (
            "按你目前的条件暂时没有完全匹配的机型。可以适当放宽预算、尺寸或系列，"
            "例如把预算提高到 3000 元档的 REDMI 电视 X 2026 系列，或者看看 55 寸的 REDMI A Pro 2025。"
        )
        return ChatResponse(answer=answer, session_id=session_id)

    top = candidates[:3]
    lines = [f"根据你的需求（{_summarize_state(state)}），给你推荐 {len(top)} 款："]
    for i, p in enumerate(top, 1):
        price_txt = f"参考价 {p['price']} 元"
        if p.get("price_low"):
            price_txt += f"（近期补贴参考价约 {p['price_low']} 元）"
        detail = [p.get("panel") or "LED 背光"]
        if p.get("zones"):
            detail.append(f"{p['zones']} 分区")
        if p.get("peak_nits"):
            detail.append(f"{p['peak_nits']} nits")
        detail.append(p.get("refresh", ""))
        detail.append(p.get("memory", ""))
        lines.append(
            f"{i}. {p['series']} {p['size']}英寸（{p['model']}）：{price_txt}；"
            f"{'，'.join([d for d in detail if d])}；亮点：{'、'.join(p.get('highlights', [])[:3])}。"
        )
    lines.append("需要我把其中两款做个详细对比，或按尺寸/预算再筛一下吗？")
    recs = [_make_recommendation(p) for p in top]
    state.last_ids = [p["id"] for p in top]
    return ChatResponse(
        answer="\n".join(lines),
        session_id=session_id,
        recommendations=recs,
        sources=_sources_for(top),
    )


def _rule_compare(products: list[dict], session_id: str) -> ChatResponse:
    a, b = products[0], products[1]
    lines = [
        f"帮你对比 {a['series']} {a['size']}英寸 和 {b['series']} {b['size']}英寸：",
        f"· {a['series']} {a['size']}英寸：参考价 {a['price']} 元"
        + (f"（近期参考低价 {a['price_low']} 元）" if a.get("price_low") else "")
        + f"，{a.get('panel')}"
        + (f"，{a['zones']} 分区" if a.get("zones") else "")
        + f"，{a.get('refresh')}，{a.get('memory')}。",
        f"· {b['series']} {b['size']}英寸：参考价 {b['price']} 元"
        + (f"（近期参考低价 {b['price_low']} 元）" if b.get("price_low") else "")
        + f"，{b.get('panel')}"
        + (f"，{b['zones']} 分区" if b.get("zones") else "")
        + f"，{b.get('refresh')}，{b.get('memory')}。",
    ]
    conclusion = []
    if a["size"] != b["size"]:
        bigger = a if a["size"] > b["size"] else b
        conclusion.append(f"{bigger['size']}英寸画面更震撼，但要看观看距离是否足够（一般至少 3 米以上更舒适）")
    if (a.get("zones") or 0) != (b.get("zones") or 0):
        better = a if (a.get("zones") or 0) > (b.get("zones") or 0) else b
        conclusion.append(f"{better['series']} {better['size']}英寸分区更多，控光和 HDR 表现更好")
    cheaper = a if a["price"] <= b["price"] else b
    conclusion.append(f"预算优先可以选 {cheaper['series']} {cheaper['size']}英寸（参考价 {cheaper['price']} 元）")
    lines.append("结论：" + "；".join(conclusion) + "。")
    lines.append("如果你告诉我主要用途（观影/游戏）和预算，我可以给出更明确的选择。")
    state_ids = [a["id"], b["id"]]
    return ChatResponse(
        answer="\n".join(lines),
        session_id=session_id,
        recommendations=[_make_recommendation(a, "对比机型"), _make_recommendation(b, "对比机型")],
        sources=_sources_for([a, b]),
    )



def answer(req: ChatRequest) -> ChatResponse:
    text = (req.message or "").strip()
    sid = req.session_id or "default"
    if not text:
        return ChatResponse(answer="请先描述一下你想买什么样的电视，例如预算、尺寸和主要用途。", session_id=sid)

    state, parsed = _update_state(sid, text)

    # 1. 信息不足且不是知识类问题 → 先追问
    is_knowledge = any(w in text for w in KNOWLEDGE_WORDS)
    has_info = bool(state.budget or state.size or state.usages or state.series)
    if not has_info and not is_knowledge and not _resolve_products(text):
        return _clarify_response(state, sid)

    # 2. 检索候选（供 Agent 兜底推荐 / 规则回复使用）
    candidates = _select_candidates(state)
    if not candidates:
        candidates = _select_candidates(SlotState(budget=state.budget), limit=5)

    # 3. 配置了 API Key：用 smolagents Agent + MySQL 工具（DeepSeek function calling）
    if config.get_api_key():
        try:
            from . import agent_smol

            last_products = [p for p in (kb.get_product(i) for i in state.last_ids[:4]) if p]
            resp = agent_smol.run_chat(
                session_id=sid,
                state_summary=_summarize_state(state),
                question=text,
                last_products=last_products,
                fallback_products=candidates,
            )
            if resp.recommendations:
                state.last_ids = [r.id for r in resp.recommendations]
            return resp
        except Exception:
            logger.exception("smolagents 调用失败，降级为本地规则回复")

    # 4. 无 Key 或 Agent 异常：本地规则（含机型/尺寸对比）
    if any(w in text for w in COMPARE_WORDS):
        products = _resolve_products(text)
        if len(products) < 2 and len(state.last_ids) >= 2 and not parsed["sizes"] and not parsed["series"]:
            prev = [kb.get_product(i) for i in state.last_ids[:2]]
            products = [p for p in prev if p]
        if len(products) >= 2:
            return _rule_compare(products[:2], sid)

    return _rule_reply(state, candidates, sid)
