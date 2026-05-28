"""Validate and normalize user preference inputs."""

import logging
import re
from typing import Any

from domain.models import BudgetTier, UserPreferences

logger = logging.getLogger(__name__)

MAX_ADDITIONAL_TAG_LENGTH = 500
MAX_ADDITIONAL_TAGS = 10


class ValidationError(ValueError):
    """Raised when user preferences fail validation."""


class PreferenceValidator:
    """Validate raw preference dicts into ``UserPreferences`` (INPUT-* edge cases)."""

    def validate(self, data: dict[str, Any] | UserPreferences) -> UserPreferences:
        if isinstance(data, UserPreferences):
            return data

        location = self._normalize_location(data.get("location", ""))
        if not location:
            raise ValidationError("Please enter a location (city or area).")

        budget_tier = self._normalize_budget(data.get("budget_tier", data.get("budget", "medium")))
        cuisines = self._normalize_cuisines(data.get("cuisines", []))
        min_rating = self._normalize_min_rating(data.get("min_rating", 0))
        additional_tags = self._normalize_additional_tags(data.get("additional_tags", data.get("additional", [])))

        return UserPreferences(
            location=location,
            budget_tier=budget_tier,
            cuisines=cuisines,
            min_rating=min_rating,
            additional_tags=additional_tags,
        )

    def _normalize_location(self, value: Any) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        return text.title()

    def _normalize_budget(self, value: Any) -> BudgetTier:
        text = str(value or "medium").strip().lower()
        mapping = {
            "low": BudgetTier.LOW,
            "medium": BudgetTier.MEDIUM,
            "high": BudgetTier.HIGH,
        }
        if text in mapping:
            return mapping[text]
        logger.debug("Invalid budget %r, defaulting to medium", value)
        return BudgetTier.MEDIUM

    def _normalize_cuisines(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            parts = [p.strip() for p in value.split(",")]
            return [p.title() for p in parts if p]
        return [str(v).strip().title() for v in value if str(v).strip()]

    def _normalize_min_rating(self, value: Any) -> float:
        try:
            rating = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(5.0, rating))

    def _normalize_additional_tags(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            raw = value
        else:
            raw = ",".join(str(v) for v in value)

        tags = []
        for part in raw.split(","):
            tag = self._sanitize_tag(part.strip())
            if tag:
                tags.append(tag)
            if len(tags) >= MAX_ADDITIONAL_TAGS:
                break

        return tags

    def _sanitize_tag(self, tag: str) -> str:
        if not tag:
            return ""
        cleaned = re.sub(r"[\r\n\t]+", " ", tag)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) > MAX_ADDITIONAL_TAG_LENGTH:
            logger.warning("Truncating additional tag to %d chars", MAX_ADDITIONAL_TAG_LENGTH)
            cleaned = cleaned[:MAX_ADDITIONAL_TAG_LENGTH]
        return cleaned
