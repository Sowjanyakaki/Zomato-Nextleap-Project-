"""Parse and enrich LLM responses; fallback when parsing or API fails."""

import json
import logging
import re
from difflib import SequenceMatcher

from app.config import TOP_N_RECOMMENDATIONS
from domain.models import RecommendationItem, RecommendationResponse, Restaurant, UserPreferences
from domain.serializer import CandidateSerializer
from integration.schemas import LLMResponseSchema

logger = logging.getLogger(__name__)


class ParseError(Exception):
    """LLM response could not be parsed into the expected schema."""


def extract_json(text: str) -> str:
    """Strip markdown fences and isolate JSON object (LLM-09)."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ParseError("No JSON object found in LLM response")
    return cleaned[start : end + 1]


def _normalize_name(name: str) -> str:
    return re.sub(r"[^\w\s]", "", name.lower()).strip()


def _find_candidate(
    name: str, candidates: list[Restaurant]
) -> Restaurant | None:
    """Match LLM restaurant name to a candidate (LLM-10, LLM-17)."""
    norm_query = _normalize_name(name)
    if not norm_query:
        return None

    best: Restaurant | None = None
    best_score = 0.0

    for candidate in candidates:
        norm_candidate = _normalize_name(candidate.name)
        if norm_query == norm_candidate:
            return candidate
        score = SequenceMatcher(None, norm_query, norm_candidate).ratio()
        if score > best_score:
            best_score = score
            best = candidate

    if best_score >= 0.9:
        return best
    return None


def _format_cuisine(restaurant: Restaurant) -> str:
    return ", ".join(restaurant.cuisines) if restaurant.cuisines else "Not specified"


def _template_explanation(restaurant: Restaurant, preferences: UserPreferences) -> str:
    cuisine_text = _format_cuisine(restaurant)
    return (
        f"Recommended for your preferences in {preferences.location}: "
        f"{cuisine_text} cuisine"
        + (f", rated {restaurant.rating}" if restaurant.rating else "")
        + "."
    )


class ResponseParser:
    """Parse LLM JSON and enrich from dataset fields only (LLM-18)."""

    def parse(
        self,
        raw_response: str,
        candidates: list[Restaurant],
        preferences: UserPreferences,
        top_n: int | None = None,
    ) -> RecommendationResponse:
        limit = top_n if top_n is not None else TOP_N_RECOMMENDATIONS
        json_text = extract_json(raw_response)
        data = json.loads(json_text)
        llm_data = LLMResponseSchema.model_validate(data)

        if not llm_data.recommendations:
            raise ParseError("LLM returned empty recommendations")

        items: list[RecommendationItem] = []
        for entry in sorted(llm_data.recommendations, key=lambda e: e.rank):
            restaurant = _find_candidate(entry.restaurant_name, candidates)
            if restaurant is None:
                logger.warning("Dropped hallucinated restaurant: %s", entry.restaurant_name)
                continue

            items.append(
                RecommendationItem(
                    restaurant_name=restaurant.name,
                    cuisine=_format_cuisine(restaurant),
                    rating=restaurant.rating,
                    estimated_cost=restaurant.cost_for_two,
                    explanation=entry.explanation or _template_explanation(restaurant, preferences),
                    rank=len(items) + 1,
                )
            )
            if len(items) >= limit:
                break

        if not items:
            raise ParseError("No valid recommendations after matching candidates")

        return RecommendationResponse(
            recommendations=items,
            summary=llm_data.summary,
            degraded_mode=False,
        )

    def fallback(
        self,
        candidates: list[Restaurant],
        preferences: UserPreferences,
        top_n: int | None = None,
    ) -> RecommendationResponse:
        """Rating-based ranking when LLM fails (LLM-19)."""
        limit = top_n if top_n is not None else TOP_N_RECOMMENDATIONS
        ranked = CandidateSerializer.rank_candidates(candidates)[:limit]

        items = [
            RecommendationItem(
                restaurant_name=r.name,
                cuisine=_format_cuisine(r),
                rating=r.rating,
                estimated_cost=r.cost_for_two,
                explanation=_template_explanation(r, preferences),
                rank=i + 1,
            )
            for i, r in enumerate(ranked)
        ]

        return RecommendationResponse(
            recommendations=items,
            summary="Showing rating-based picks (AI explanations unavailable).",
            degraded_mode=True,
        )
