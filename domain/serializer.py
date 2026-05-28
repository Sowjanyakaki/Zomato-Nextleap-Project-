"""Serialize restaurant candidates for LLM prompts."""

from app.config import MAX_CANDIDATES_FOR_LLM
from domain.models import Restaurant, UserPreferences


class CandidateSerializer:
    """Prepare compact, ranked candidate dicts for the integration layer."""

    @staticmethod
    def rank_candidates(candidates: list[Restaurant]) -> list[Restaurant]:
        """Sort by rating (desc), then votes (desc). Null ratings sort last."""
        return sorted(
            candidates,
            key=lambda r: (r.rating is not None, r.rating or 0.0, r.votes),
            reverse=True,
        )

    @classmethod
    def serialize(
        cls,
        candidates: list[Restaurant],
        preferences: UserPreferences,
        max_count: int | None = None,
    ) -> list[dict]:
        """
        Return top N candidates as compact dicts for prompt building.

        Additional tags are included for LLM reasoning (FILTER-08); not used to drop rows.
        """
        limit = max_count if max_count is not None else MAX_CANDIDATES_FOR_LLM
        ranked = cls.rank_candidates(candidates)[:limit]

        return [
            {
                "name": r.name,
                "city": r.city,
                "location": r.location,
                "cuisines": r.cuisines,
                "rating": r.rating,
                "cost_for_two": r.cost_for_two,
                "votes": r.votes,
                "rest_type": r.rest_type,
            }
            for r in ranked
        ]

    @classmethod
    def serialize_with_context(
        cls,
        candidates: list[Restaurant],
        preferences: UserPreferences,
        max_count: int | None = None,
    ) -> dict:
        """Wrap serialized candidates with preference context for prompts."""
        return {
            "preferences": {
                "location": preferences.location,
                "budget_tier": preferences.budget_tier.value,
                "cuisines": preferences.cuisines,
                "min_rating": preferences.min_rating,
                "additional_tags": preferences.additional_tags,
            },
            "candidates": cls.serialize(candidates, preferences, max_count),
        }
