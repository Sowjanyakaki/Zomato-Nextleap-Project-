"""JSON schemas for LLM request/response validation."""

from pydantic import BaseModel, Field


class LLMRecommendationEntry(BaseModel):
    """One ranked item as returned by the LLM (explanation only; numbers from dataset)."""

    restaurant_name: str
    rank: int = Field(ge=1)
    explanation: str = ""


class LLMResponseSchema(BaseModel):
    """Expected JSON shape from the LLM."""

    recommendations: list[LLMRecommendationEntry] = Field(default_factory=list)
    summary: str | None = None
