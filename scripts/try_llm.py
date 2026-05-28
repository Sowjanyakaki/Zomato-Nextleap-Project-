"""End-to-end demo: filter → Groq LLM recommendations."""

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from data.repository import RestaurantRepository
from domain.filter_service import create_filter_service
from domain.models import BudgetTier, UserPreferences
from integration.llm_client import MockLLMClient, create_llm_client
from integration.recommendation_engine import RecommendationEngine


def _safe_print(text: str) -> None:
    print(text.encode("ascii", errors="replace").decode("ascii"))


def main() -> None:
    if not os.getenv("GROQ_API_KEY") and os.getenv("LLM_PROVIDER", "groq") != "mock":
        print("Set GROQ_API_KEY in .env or use LLM_PROVIDER=mock")
        sys.exit(1)

    repo = RestaurantRepository()
    repo.ensure_loaded()
    restaurants = repo.get_all()
    filter_service = create_filter_service(restaurants)

    prefs = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        min_rating=4.0,
        budget_tier=BudgetTier.MEDIUM,
        additional_tags=["romantic"],
    )

    filter_result = filter_service.filter(restaurants, prefs)
    _safe_print(f"Candidates after filter: {len(filter_result.candidates)}")

    if not filter_result.candidates:
        _safe_print(filter_result.message or "No matches.")
        return

    if os.getenv("LLM_PROVIDER", "groq").lower() == "mock" and filter_result.candidates:
        top = filter_result.candidates[0]
        mock_payload = {
            "recommendations": [
                {
                    "restaurant_name": top.name,
                    "rank": 1,
                    "explanation": f"Top pick for {prefs.cuisines} in {prefs.location}.",
                }
            ],
            "summary": "Mock LLM response for demo.",
        }
        llm = MockLLMClient(json.dumps(mock_payload))
    else:
        llm = create_llm_client()

    engine = RecommendationEngine(llm_client=llm)
    response = engine.recommend(
        prefs,
        filter_result.candidates,
        filter_result.serialized_candidates,
    )

    if response.degraded_mode:
        _safe_print("[Degraded mode - fallback ranking]")

    if response.summary:
        _safe_print(f"\nSummary: {response.summary}")

    _safe_print("\nRecommendations:")
    for item in response.recommendations:
        _safe_print(
            f"  #{item.rank} {item.restaurant_name} | {item.cuisine} | "
            f"rating={item.rating} | INR {item.estimated_cost}"
        )
        _safe_print(f"     {item.explanation}")


if __name__ == "__main__":
    main()
