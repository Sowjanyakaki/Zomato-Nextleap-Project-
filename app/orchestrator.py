"""End-to-end recommendation pipeline orchestration."""

import logging
import time
from typing import Any

from app.validators import PreferenceValidator, ValidationError
from data.loader import DatasetLoadError
from data.repository import RestaurantRepository
from domain.filter_service import RestaurantFilterService, create_filter_service
from domain.models import RecommendationResponse, UserPreferences
from integration.llm_client import LLMClient, create_llm_client
from integration.recommendation_engine import RecommendationEngine

logger = logging.getLogger(__name__)


class RecommendationOrchestrator:
    """
    Single entry point: ``get_recommendations(preferences) → RecommendationResponse``.

    Sequence: validate → load data → filter → LLM (or skip if empty) → return DTOs.
    """

    def __init__(
        self,
        repository: RestaurantRepository | None = None,
        validator: PreferenceValidator | None = None,
        filter_service: RestaurantFilterService | None = None,
        recommendation_engine: RecommendationEngine | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        self._repository = repository or RestaurantRepository()
        self._validator = validator or PreferenceValidator()
        self._filter_service = filter_service
        self._llm_client = llm_client
        self._engine = recommendation_engine

    def get_recommendations(
        self,
        preferences: dict[str, Any] | UserPreferences,
    ) -> RecommendationResponse:
        """Run the full pipeline with validation and error handling."""
        pipeline_start = time.perf_counter()

        try:
            prefs = self._validator.validate(preferences)
        except ValidationError as exc:
            logger.warning("Validation failed: %s", exc)
            return RecommendationResponse(recommendations=[], message=str(exc))

        try:
            self._repository.ensure_loaded()
        except DatasetLoadError as exc:
            logger.error("Dataset load failed: %s", exc)
            return RecommendationResponse(
                recommendations=[],
                message=(
                    "Could not load the restaurant dataset. Check your internet connection "
                    "and try again."
                ),
            )
        except Exception as exc:
            logger.exception("Unexpected error loading dataset")
            return RecommendationResponse(
                recommendations=[],
                message=f"An unexpected error occurred while loading data: {exc}",
            )

        restaurants = self._repository.get_all()
        filter_service = self._filter_service or create_filter_service(restaurants)

        filter_start = time.perf_counter()
        filter_result = filter_service.filter(restaurants, prefs)
        logger.info(
            "Filter stage: %d → %d candidates in %.2fs",
            filter_result.total_before_filter,
            len(filter_result.candidates),
            time.perf_counter() - filter_start,
        )

        if not filter_result.candidates:
            message = filter_result.message or self._empty_filter_message(prefs)
            return RecommendationResponse(recommendations=[], message=message)

        engine = self._engine or RecommendationEngine(llm_client=self._llm_client or create_llm_client())

        llm_start = time.perf_counter()
        try:
            response = engine.recommend(
                prefs,
                filter_result.candidates,
                filter_result.serialized_candidates,
            )
        except Exception as exc:
            logger.exception("Recommendation engine failed")
            from integration.response_parser import ResponseParser

            response = ResponseParser().fallback(
                filter_result.candidates, prefs
            )
            response = response.model_copy(
                update={
                    "message": f"AI service error; showing rating-based picks. ({exc})",
                    "degraded_mode": True,
                }
            )

        logger.info("LLM stage completed in %.2fs", time.perf_counter() - llm_start)
        logger.info("Pipeline total: %.2fs", time.perf_counter() - pipeline_start)
        return response

    def _empty_filter_message(self, prefs: UserPreferences) -> str:
        """Build helpful empty-state message with city suggestions (INPUT-08)."""
        base = (
            f"No restaurants match your filters in {prefs.location!r}. "
            "Try lowering the minimum rating, broadening cuisine, or changing budget."
        )
        try:
            cities = self._repository.get_cities()
            if cities and prefs.location.title() not in cities:
                suggestions = ", ".join(cities[:5])
                return f"{base} Available cities in dataset: {suggestions}."
        except Exception:
            pass
        return base
