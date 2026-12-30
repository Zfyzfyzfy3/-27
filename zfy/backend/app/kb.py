"""商品知识库：数据存储在 MySQL（表 products / product_meta），提供筛选与检索。"""

import json
from typing import Optional

from . import db

# 表字段与对外字段保持一致，system 在库中列名为 os（避免 MySQL 保留字）
_COLUMNS = (
    "id, brand, series, model, size, price, price_low, price_note, panel, resolution, "
    "zones, peak_nits, refresh, color, memory, speaker, hdmi, `os` AS `system`, "
    "highlights, best_for, `release`, source"
)


def _normalize_json(value) -> list:
    if value is None:
        return []
    if isinstance(value, (str, bytes, bytearray)):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except (ValueError, TypeError):
            return []
    if isinstance(value, list):
        return value
    return []


def _row_to_product(row: dict) -> dict:
    p = dict(row)
    p["highlights"] = _normalize_json(p.get("highlights"))
    p["best_for"] = _normalize_json(p.get("best_for"))
    return p


def load_products() -> list[dict]:
    rows = db.query_all(f"SELECT {_COLUMNS} FROM products ORDER BY size, price")
    return [_row_to_product(r) for r in rows]


def get_meta() -> dict:
    try:
        rows = db.query_all("SELECT k, v FROM product_meta")
    except Exception:
        return {"updated": None, "source_note": None}
    meta = {r["k"]: r["v"] for r in rows}
    return {"updated": meta.get("updated"), "source_note": meta.get("source_note")}


def get_product(pid: str) -> Optional[dict]:
    row = db.query_one(f"SELECT {_COLUMNS} FROM products WHERE id = :pid LIMIT 1", {"pid": pid})
    return _row_to_product(row) if row else None


def filter_products(
    size: Optional[int] = None,
    max_price: Optional[int] = None,
    min_price: Optional[int] = None,
    series: Optional[str] = None,
    keyword: Optional[str] = None,
) -> list[dict]:
    where: list[str] = []
    params: dict = {}

    if size:
        where.append("size = :size")
        params["size"] = size
    if max_price is not None:
        where.append("(price <= :max_price OR (price_low IS NOT NULL AND price_low <= :max_price))")
        params["max_price"] = max_price
    if min_price is not None:
        where.append("price >= :min_price")
        params["min_price"] = min_price
    if series:
        where.append("series LIKE :series")
        params["series"] = f"%{series}%"
    if keyword:
        where.append(
            "(series LIKE :kw OR model LIKE :kw OR panel LIKE :kw "
            "OR CAST(highlights AS CHAR) LIKE :kw OR CAST(best_for AS CHAR) LIKE :kw)"
        )
        params["kw"] = f"%{keyword}%"

    sql = f"SELECT {_COLUMNS} FROM products"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY size, price"
    rows = db.query_all(sql, params)
    return [_row_to_product(r) for r in rows]
