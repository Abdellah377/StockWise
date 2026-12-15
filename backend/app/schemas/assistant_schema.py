from __future__ import annotations

from pydantic import BaseModel, Field


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class RecommendationCard(BaseModel):
    ingredient_name: str
    unit: str
    usable_stock: float
    predicted_demand: float | None = None
    recommended_quantity: float
    requested_delivery_date: str | None = None
    estimated_cost: float | None = None
    explanation: str = ""
    warnings: list[str] = []
    source: str = "purchasing_optimizer"


class AssistantChatResponse(BaseModel):
    reply: str
    recommendations: list[RecommendationCard] = []
    warnings: list[str] = []
    tools_used: list[str] = []
    conversation_id: str
