"""Domain models for restaurants, preferences, and preprocessing metadata."""

from enum import Enum

from pydantic import BaseModel, Field, field_validator


class BudgetTier(str, Enum):
    """User budget preference."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Restaurant(BaseModel):
    """Normalized restaurant record from the Zomato dataset."""

    id: int
    name: str
    city: str
    location: str
    address: str
    cuisines: list[str] = Field(default_factory=list)
    rating: float | None = None
    cost_for_two: int | None = None
    votes: int = 0
    rest_type: str | None = None
    online_order: bool | None = None

    model_config = {"frozen": True}


class UserPreferences(BaseModel):
    """Validated user inputs for restaurant filtering."""

    location: str
    budget_tier: BudgetTier = BudgetTier.MEDIUM
    cuisines: list[str] = Field(default_factory=list)
    min_rating: float = Field(default=0.0, ge=0.0, le=5.0)
    additional_tags: list[str] = Field(default_factory=list)

    model_config = {"frozen": True}

    @field_validator("location", mode="before")
    @classmethod
    def strip_location(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("cuisines", "additional_tags", mode="before")
    @classmethod
    def normalize_string_list(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            parts = [p.strip() for p in value.split(",")]
            return [p for p in parts if p]
        return [str(v).strip() for v in value if str(v).strip()]

    @field_validator("budget_tier", mode="before")
    @classmethod
    def normalize_budget(cls, value: object) -> BudgetTier | str:
        if isinstance(value, BudgetTier):
            return value
        text = str(value).strip().lower()
        mapping = {"low": BudgetTier.LOW, "medium": BudgetTier.MEDIUM, "high": BudgetTier.HIGH}
        if text in mapping:
            return mapping[text]
        return BudgetTier.MEDIUM


class RecommendationItem(BaseModel):
    """Single recommendation shown to the user (enriched from dataset)."""

    restaurant_name: str
    cuisine: str
    rating: float | None = None
    estimated_cost: int | None = None
    explanation: str
    rank: int

    model_config = {"frozen": True}


class RecommendationResponse(BaseModel):
    """Final ranked recommendations from the LLM pipeline."""

    recommendations: list[RecommendationItem] = Field(default_factory=list)
    summary: str | None = None
    degraded_mode: bool = False
    message: str | None = None

    model_config = {"frozen": True}


class FilterResult(BaseModel):
    """Output of the filter pipeline including metadata for downstream layers."""

    candidates: list[Restaurant] = Field(default_factory=list)
    serialized_candidates: list[dict] = Field(default_factory=list)
    total_before_filter: int = 0
    budget_filter_skipped: bool = False
    message: str | None = None

    model_config = {"frozen": True}


class PreprocessStats(BaseModel):
    """Summary of preprocessing run for logging and documentation."""

    total_rows: int = 0
    dropped_missing_name: int = 0
    dropped_invalid_rows: int = 0
    rows_without_rating: int = 0
    rows_without_cost: int = 0
    final_rows: int = 0

    @property
    def dropped_total(self) -> int:
        return self.dropped_missing_name + self.dropped_invalid_rows

    @property
    def dropped_pct(self) -> float:
        if self.total_rows == 0:
            return 0.0
        return round(100.0 * self.dropped_total / self.total_rows, 2)
