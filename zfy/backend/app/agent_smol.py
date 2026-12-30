"""基于开源框架 smolagents 的售前导购 Agent。

- 模型：DeepSeek（OpenAI 兼容，OpenAIServerModel + function calling）
- 系统提示词：app/prompts/system.md
- 工具：app/tools.py 中的 3 个 MySQL 查询工具（检索 / 详情 / 对比）
"""

import json
import re
from typing import Optional

from smolagents import LogLevel, OpenAIServerModel, ToolCallingAgent

from . import config, kb
from .schemas import ChatResponse, Recommendation
from .tools import ALL_TOOLS

PROMPT_FILE = config.BACKEND_DIR / "app" / "prompts" / "system.md"


def _system_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8")


def _build_agent(max_steps: int) -> ToolCallingAgent:
    model = OpenAIServerModel(
        model_id=config.get_model(),
        api_base=config.get_base_url().rstrip("/") + "/v1",
        api_key=config.get_api_key(),
        client_kwargs={"timeout": config.get_timeout(), "max_retries": 1},
    )
    return ToolCallingAgent(
        tools=ALL_TOOLS,
        model=model,
        instructions=_system_prompt(),
        max_steps=max_steps,
        verbosity_level=LogLevel.ERROR,
        return_full_result=True,
    )


def _clean_answer(text: str) -> str:
    """去掉模型偶尔输出的 Markdown 加粗/标题符号，前端按纯文本展示。"""
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    cleaned = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-*•]\s+", "· ", cleaned)
    return cleaned.strip()


def _parse_json_any(text) -> Optional[dict]:
    if isinstance(text, dict):
        return text
    if not isinstance(text, str):
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _ids_from_traces(steps: list) -> list[str]:
    """从 smolagents 的工具调用轨迹中收集被查询过的商品 id（优先最近一次检索/对比）。"""
    ordered: list[str] = []
    for step in steps or []:
        if not isinstance(step, dict):
            continue
        for tc in step.get("tool_calls") or []:
            fn = (tc or {}).get("function") or {}
            name = fn.get("name")
            args = fn.get("arguments")
            args = _parse_json_any(args) or (args if isinstance(args, dict) else {})
            if name == "search_products":
                # 检索结果从 observations 解析
                pass
            elif name in ("compare_products", "get_product_detail"):
                for key in ("product_id", "product_id_1", "product_id_2"):
                    pid = args.get(key)
                    if isinstance(pid, str) and pid and pid not in ordered:
                        ordered.append(pid)
        observations = step.get("observations")
        chunks = observations if isinstance(observations, list) else [observations]
        for chunk in chunks:
            obs = _parse_json_any(chunk)
            if not obs:
                continue
            for item in obs.get("items") or []:
                pid = item.get("id")
                if isinstance(pid, str) and pid not in ordered:
                    ordered.append(pid)
            for key in ("a", "b"):
                obj = obs.get(key)
                if isinstance(obj, dict) and obj.get("id") and obj["id"] not in ordered:
                    ordered.append(obj["id"])
    return ordered


def _mentioned_products(answer: str) -> list[dict]:
    """按回答里出现的型号/系列+尺寸，匹配商品库中的机型（保持出现顺序）。"""
    products = kb.load_products()
    al = answer.lower()
    hits: list[tuple[int, dict]] = []
    for p in products:
        pos = al.find(p["model"].lower())
        if pos >= 0:
            hits.append((pos, p))
    if not hits:
        for p in products:
            pos = al.find(p["series"].lower())
            if pos < 0:
                continue
            tail = al[pos : pos + len(p["series"]) + 24]
            if re.search(rf"{p['size']}\s*(?:英寸|寸|吋)", tail) or re.search(
                rf"(?:英寸|寸|吋)\s*{p['size']}(?!\d)", tail
            ):
                hits.append((pos, p))
    hits.sort(key=lambda x: x[0])
    result: list[dict] = []
    seen: set[str] = set()
    for _, p in hits:
        if p["id"] not in seen:
            seen.add(p["id"])
            result.append(p)
    return result


def _reason_for(answer: str, p: dict) -> str:
    keys = [p["model"].lower(), p["series"].lower()]
    for chunk in re.split(r"[\n。；;]", answer):
        c = chunk.strip()
        if not c:
            continue
        cl = c.lower()
        if any(k in cl for k in keys):
            sentence = c.lstrip("-*#• ").strip()
            return sentence[:90]
    best = "、".join(p.get("best_for", [])[:3])
    if p.get("highlights"):
        best += f"；{p['highlights'][0]}"
    return best


def _make_rec(p: dict, reason: str) -> Recommendation:
    tags = [t for t in [p.get("panel"), f"{p['zones']}区分区" if p.get("zones") else None, p.get("memory")] if t]
    return Recommendation(
        id=p["id"],
        series=p["series"],
        model=p["model"],
        size=p["size"],
        price=p["price"],
        price_low=p.get("price_low"),
        tags=tags,
        reason=reason[:100],
    )


def _build_task(state_summary: str, question: str, last_products: list[dict]) -> str:
    lines = [f"用户已有需求：{state_summary}"]
    if last_products:
        refs = "、".join(f"{p['series']} {p['size']}英寸（id={p['id']}）" for p in last_products[:4])
        lines.append(f"上一轮推荐机型（用户说「这两款/刚才的」时指它们）：{refs}")
    lines.append(f"用户本轮输入：{question}")
    return "\n".join(lines)


def run_chat(
    session_id: str,
    state_summary: str,
    question: str,
    last_products: list[dict],
    fallback_products: list[dict],
) -> ChatResponse:
    """运行 smolagents 导购 Agent，返回统一 ChatResponse；异常由调用方降级处理。"""
    agent = _build_agent(max_steps=config.get_max_steps())
    result = agent.run(_build_task(state_summary, question, last_products))
    answer = _clean_answer(str(getattr(result, "output", result) or ""))
    if not answer:
        raise ValueError("agent 返回空回答")

    steps = getattr(result, "steps", []) or []
    tool_ids = _ids_from_traces(steps)
    mentioned = _mentioned_products(answer)

    chosen: list[dict] = []
    seen: set[str] = set()
    for p in mentioned:
        if len(chosen) >= 4:
            break
        if p["id"] not in seen:
            seen.add(p["id"])
            chosen.append(p)
    for pid in tool_ids:
        if len(chosen) >= 4:
            break
        if pid in seen:
            continue
        p = kb.get_product(pid)
        if p:
            seen.add(pid)
            chosen.append(p)
    if not chosen:
        chosen = fallback_products[:3]

    recs = [_make_rec(p, _reason_for(answer, p)) for p in chosen]
    sources: list[str] = []
    for p in chosen:
        s = p.get("source")
        if s and s not in sources:
            sources.append(s)

    return ChatResponse(
        answer=answer,
        session_id=session_id,
        recommendations=recs,
        sources=sources[:3],
    )
