from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    session_id: str = "default"
    message: str = Field(description="用户当前问题")
    history: list[ChatMessage] = Field(default_factory=list, description="历史消息（可选）")


class Recommendation(BaseModel):
    id: str
    series: str
    model: str
    size: int
    price: int
    price_low: Optional[int] = None
    tags: list[str] = Field(default_factory=list)
    reason: str = ""


class ChatResponse(BaseModel):
    answer: str
    module: Literal["presale"] = "presale"
    owner: str = "zfy"
    session_id: str
    recommendations: list[Recommendation] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
