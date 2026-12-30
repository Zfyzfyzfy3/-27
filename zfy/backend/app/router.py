from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from . import agent, kb
from .schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["presale"])


@router.post("/api/presale/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    return agent.answer(req)


@router.get("/api/presale/products")
def list_products(
    size: Optional[int] = Query(default=None, description="屏幕尺寸（英寸）"),
    min_price: Optional[int] = Query(default=None, description="价格下限（元）"),
    max_price: Optional[int] = Query(default=None, description="预算上限（元）"),
    series: Optional[str] = Query(default=None, description="系列关键字，如 S Mini LED"),
    q: Optional[str] = Query(default=None, description="关键字检索"),
    limit: int = Query(default=100, ge=1, le=100),
):
    items = kb.filter_products(size=size, max_price=max_price, min_price=min_price, series=series, keyword=q)
    return {"total": len(items), "items": items[:limit], "meta": kb.get_meta()}


@router.get("/api/presale/products/{pid}")
def product_detail(pid: str):
    product = kb.get_product(pid)
    if not product:
        raise HTTPException(status_code=404, detail="product not found")
    return product
