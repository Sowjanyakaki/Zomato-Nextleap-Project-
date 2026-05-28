"""Deterministic restaurant filtering by user preferences."""

import logging

from domain.constants import CITY_ALIASES
from domain.budget_mapper import BudgetMapper
from domain.models import BudgetTier, FilterResult, Restaurant, UserPreferences
from domain.serializer import CandidateSerializer

logger = logging.getLogger(__name__)


def normalize_city_name(location: str) -> str:
    """Normalize city/location query using known aliases (DATA-15)."""
    text = location.strip()
    if not text:
        return ""
    return CITY_ALIASES.get(text.lower(), text)


class RestaurantFilterService:
    """
    Apply hard filters before LLM calls (retrieve-then-reason).

    Filter order: location → cuisine → rating → budget.
    Additional tags are not hard-filtered (passed to LLM via serializer).
    """

    def __init__(self, budget_mapper: BudgetMapper | None = None) -> None:
        self._budget_mapper = budget_mapper or BudgetMapper()

    @property
    def budget_mapper(self) -> BudgetMapper:
        return self._budget_mapper

    def filter(
        self,
        restaurants: list[Restaurant],
        preferences: UserPreferences,
    ) -> FilterResult:
        """Filter restaurants and serialize top candidates for the LLM."""
        total = len(restaurants)
        if total == 0:
            return FilterResult(
                candidates=[],
                serialized_candidates=[],
                total_before_filter=0,
                message="No restaurants in dataset.",
            )

        candidates = restaurants
        candidates = self._apply_location(candidates, preferences.location)
        candidates = self._apply_cuisine(candidates, preferences.cuisines)
        candidates = self._apply_rating(candidates, preferences.min_rating)
        candidates, budget_skipped = self._apply_budget(candidates, preferences.budget_tier)

        if not candidates:
            return FilterResult(
                candidates=[],
                serialized_candidates=[],
                total_before_filter=total,
                budget_filter_skipped=budget_skipped,
                message=(
                    f"No restaurants match your filters in {preferences.location!r}. "
                    "Try lowering the minimum rating, broadening cuisine, or changing budget."
                ),
            )

        serialized = CandidateSerializer.serialize(candidates, preferences)

        logger.info(
            "Filter %d → %d candidates (location=%r, cuisines=%s, min_rating=%s, budget=%s)",
            total,
            len(candidates),
            preferences.location,
            preferences.cuisines or "any",
            preferences.min_rating,
            preferences.budget_tier.value,
        )

        return FilterResult(
            candidates=candidates,
            serialized_candidates=serialized,
            total_before_filter=total,
            budget_filter_skipped=budget_skipped,
        )

    def _apply_location(
        self, restaurants: list[Restaurant], location_query: str
    ) -> list[Restaurant]:
        query = location_query.strip()
        if not query:
            return restaurants

        normalized_query = normalize_city_name(query).lower()
        query_lower = query.lower()

        def matches(restaurant: Restaurant) -> bool:
            city = restaurant.city.lower()
            area = restaurant.location.lower()
            normalized_city = normalize_city_name(restaurant.city).lower()

            if normalized_query in (city, normalized_city):
                return True
            if query_lower in (city, normalized_city):
                return True
            if query_lower == area:
                return True
            if area.startswith(query_lower) or area.endswith(query_lower):
                return True
            if f" {query_lower} " in f" {area} ":
                return True
            return False

        return [r for r in restaurants if matches(r)]

    def _apply_cuisine(
        self, restaurants: list[Restaurant], cuisines: list[str]
    ) -> list[Restaurant]:
        if not cuisines:
            return restaurants

        user_cuisines = [c.lower().strip() for c in cuisines if c.strip()]

        def matches(restaurant: Restaurant) -> bool:
            rest_cuisines = [c.lower() for c in restaurant.cuisines]
            for user_c in user_cuisines:
                for rest_c in rest_cuisines:
                    if user_c == rest_c:
                        return True
                    if user_c in rest_c.split():
                        return True
            return False

        return [r for r in restaurants if matches(r)]

    def _apply_rating(
        self, restaurants: list[Restaurant], min_rating: float
    ) -> list[Restaurant]:
        if min_rating <= 0:
            return restaurants

        return [
            r
            for r in restaurants
            if r.rating is not None and r.rating >= min_rating
        ]

    def _apply_budget(
        self, restaurants: list[Restaurant], tier: BudgetTier
    ) -> tuple[list[Restaurant], bool]:
        """
        Filter by cost band. Returns (filtered_list, budget_filter_skipped).

        Rows with unknown cost are kept (FILTER-06). If no row has cost data,
        budget filter is skipped entirely.
        """
        with_cost = [r for r in restaurants if r.cost_for_two is not None]
        if not with_cost:
            return restaurants, True

        cost_range = self._budget_mapper.get_range(tier)
        filtered = [
            r
            for r in restaurants
            if r.cost_for_two is None or cost_range.contains(r.cost_for_two)
        ]
        return filtered, False


def create_filter_service(restaurants: list[Restaurant]) -> RestaurantFilterService:
    """Build a filter service with budget tiers fitted to dataset costs."""
    mapper = BudgetMapper()
    mapper.fit_from_restaurants(restaurants)
    return RestaurantFilterService(budget_mapper=mapper)
