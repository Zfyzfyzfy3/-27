"""售前接口冒烟测试：使用 TestClient，强制关闭 LLM 走本地规则，离线可跑。

运行：cd zfy/backend && python -m pytest tests -q
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app import kb
from app.main import app

client = TestClient(app)


def setup_module(module):
    os.environ["LLM_API_KEY"] = ""
    os.environ.pop("DEEPSEEK_API_KEY", None)


def test_health_and_products():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["module"] == "presale"

    r = client.get("/api/presale/products", params={"size": 55, "max_price": 3000})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 1
    assert all(p["size"] == 55 for p in data["items"])


def test_products_dataset_size():
    products = kb.load_products()
    assert len(products) >= 60
    ids = [p["id"] for p in products]
    assert len(ids) == len(set(ids))
    series = {p["series"] for p in products}
    assert "REDMI 电视 A Pro 2027" in series
    assert "小米电视 A 竞技版" in series


def test_clarify_when_no_slots():
    r = client.post("/api/presale/chat", json={"session_id": "t-clarify", "message": "你好"})
    assert r.status_code == 200
    data = r.json()
    assert data["owner"] == "zfy"
    assert data["recommendations"] == []
    assert "预算" in data["answer"]


def test_recommend_budget_size():
    r = client.post(
        "/api/presale/chat",
        json={"session_id": "t-rec", "message": "预算3000元，想买55寸的电视，主要看电影"},
    )
    assert r.status_code == 200
    data = r.json()
    recs = data["recommendations"]
    assert 1 <= len(recs) <= 3
    assert all(rec["size"] == 55 for rec in recs)
    assert all(rec["price"] <= 3000 or (rec["price_low"] or 10**9) <= 3000 for rec in recs)


def test_followup_memory():
    sid = "t-mem"
    client.post("/api/presale/chat", json={"session_id": sid, "message": "预算4000元"})
    r = client.post("/api/presale/chat", json={"session_id": sid, "message": "主要接PS5打游戏，客厅用"})
    data = r.json()
    recs = data["recommendations"]
    assert recs, data["answer"]
    assert any("X 2026" in rec["series"] or "Mini LED" in rec["series"] for rec in recs)


def test_compare():
    r = client.post(
        "/api/presale/chat",
        json={"session_id": "t-cmp", "message": "小米电视S Mini LED 2026 65寸和75寸对比一下"},
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["recommendations"]) == 2
    assert {rec["size"] for rec in data["recommendations"]} == {65, 75}


def test_agent_tools_mysql():
    import json

    from app.tools import ALL_TOOLS

    tools = {t.name: t for t in ALL_TOOLS}
    assert set(tools) == {"search_products", "get_product_detail", "compare_products"}

    res = json.loads(tools["search_products"](size="65", max_price=4000, series="", keyword=""))
    assert res["total"] >= 1
    assert all(item["size"] == 65 for item in res["items"])

    detail = json.loads(tools["get_product_detail"](product_id="xiaomi-s-2026-65"))
    assert detail["model"] == "L65MC-S"

    cmp_res = json.loads(
        tools["compare_products"](product_id_1="xiaomi-s-2026-65", product_id_2="xiaomi-s-2026-75")
    )
    assert cmp_res["a"]["size"] == 65 and cmp_res["b"]["size"] == 75
    assert "背光分区数" in cmp_res["compare"]


def test_slot_parsing_edge_cases():
    from app.agent import parse_slots

    assert parse_slots("预算 4000 到 5000，55-65寸都行")["budget"] == 5000
    assert parse_slots("2026款电视，预算3000左右")["budget"] == 3000
    assert parse_slots("预算 4 千左右")["budget"] == 4000
    assert "x" in parse_slots("红米电视X 2026 值得买吗")["series"]
    assert parse_slots("2026款小米电视 S Mini LED 有哪些尺寸")["sizes"] == [] and parse_slots(
        "2026款小米电视 S Mini LED 有哪些尺寸"
    )["budget"] is None


def test_product_404_and_healthz_db():
    assert client.get("/api/presale/products/not-exist-id").status_code == 404

    r = client.get("/healthz")
    assert r.status_code == 200
    data = r.json()
    assert data["db_ok"] is True
    assert data["agent"] == "smolagents"
