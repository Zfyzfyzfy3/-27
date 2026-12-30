"""供 smolagents Agent 调用的 MySQL 商品库工具。"""

import json

from smolagents import tool

from . import kb


def _brief(p: dict) -> dict:
    return {
        "id": p["id"],
        "series": p["series"],
        "model": p["model"],
        "size": p["size"],
        "price": p["price"],
        "price_low": p.get("price_low"),
        "price_note": p.get("price_note"),
        "panel": p.get("panel"),
        "resolution": p.get("resolution"),
        "zones": p.get("zones"),
        "peak_nits": p.get("peak_nits"),
        "refresh": p.get("refresh"),
        "memory": p.get("memory"),
        "speaker": p.get("speaker"),
        "hdmi": p.get("hdmi"),
        "highlights": p.get("highlights", []),
        "best_for": p.get("best_for", []),
    }


@tool
def search_products(size: str = "", max_price: int = 0, series: str = "", keyword: str = "") -> str:
    """从 MySQL 小米电视商品库按条件检索候选机型（按适配度返回精简参数）。

    Args:
        size: 屏幕尺寸（英寸），例如 "65"；不限制时传空字符串。
        max_price: 用户预算上限（元）；不限制时传 0。
        series: 系列关键字，例如 "S Mini LED"、"REDMI X"、"A Pro"；不限制时传空字符串。
        keyword: 其他关键字（面板/亮点/用途词，如 "Mini LED"、"游戏"）；不限制时传空字符串。

    Returns:
        JSON 字符串：{"total": 命中数量, "items": [候选机型精简参数...]}，最多返回 10 条。
    """
    sz = int(size) if str(size).strip().isdigit() else None
    budget = max_price if isinstance(max_price, int) and max_price > 0 else None
    items = kb.filter_products(
        size=sz,
        max_price=budget,
        series=series.strip() or None,
        keyword=keyword.strip() or None,
    )
    if budget is not None:
        # 优先参考价在预算内的机型，再按价格升序，最多 10 条
        items.sort(key=lambda p: (p["price"] > budget, abs(p["size"] - (sz or p["size"])), p["price"]))
    within_budget = sum(1 for p in items if budget is None or p["price"] <= budget or (p.get("price_low") or 10**9) <= budget)
    return json.dumps(
        {"total": len(items), "within_budget": within_budget, "items": [_brief(p) for p in items[:10]]},
        ensure_ascii=False,
    )


@tool
def get_product_detail(product_id: str) -> str:
    """按商品 id 从 MySQL 查询单个机型的完整参数详情。

    Args:
        product_id: 商品 id，例如 "xiaomi-s-2026-65"、"redmi-x-2026-55"。

    Returns:
        单个机型的完整参数 JSON；未找到时返回 {"error": "product not found"}。
    """
    p = kb.get_product(product_id.strip())
    if not p:
        return json.dumps({"error": "product not found"}, ensure_ascii=False)
    detail = _brief(p)
    detail.update({"color": p.get("color"), "system": p.get("system"), "release": p.get("release")})
    return json.dumps(detail, ensure_ascii=False)


@tool
def compare_products(product_id_1: str, product_id_2: str) -> str:
    """从 MySQL 读取两款机型并生成逐项参数对比，用于回答「哪款好 / 区别 / 怎么选」。

    Args:
        product_id_1: 第一款机型商品 id。
        product_id_2: 第二款机型商品 id。

    Returns:
        JSON 字符串，包含两款机型的并列参数与差异项。
    """
    a = kb.get_product(product_id_1.strip())
    b = kb.get_product(product_id_2.strip())
    if not a or not b:
        return json.dumps({"error": "product not found"}, ensure_ascii=False)
    dims = [
        ("size", "尺寸(英寸)"),
        ("price", "参考价(元)"),
        ("price_low", "近期补贴参考价(元)"),
        ("panel", "背光/面板"),
        ("zones", "背光分区数"),
        ("peak_nits", "峰值亮度(nits)"),
        ("refresh", "刷新率"),
        ("memory", "内存+存储"),
        ("speaker", "音响"),
        ("hdmi", "HDMI 接口"),
        ("best_for", "适合场景"),
        ("highlights", "主要亮点"),
    ]
    table = {}
    for key, label in dims:
        table[label] = {a["series"] + f" {a['size']}英寸": a.get(key), b["series"] + f" {b['size']}英寸": b.get(key)}
    return json.dumps(
        {
            "a": {"id": a["id"], "series": a["series"], "model": a["model"], "size": a["size"], "price": a["price"]},
            "b": {"id": b["id"], "series": b["series"], "model": b["model"], "size": b["size"], "price": b["price"]},
            "compare": table,
        },
        ensure_ascii=False,
    )


ALL_TOOLS = [search_products, get_product_detail, compare_products]
