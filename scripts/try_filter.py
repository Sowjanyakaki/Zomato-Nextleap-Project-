"""Quick manual check for Phase 2 filtering against loaded repository."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from data.repository import RestaurantRepository
from domain.filter_service import create_filter_service
from domain.models import BudgetTier, UserPreferences


def main() -> None:
    repo = RestaurantRepository()
    repo.ensure_loaded()
    restaurants = repo.get_all()
    service = create_filter_service(restaurants)

    print("Budget tiers:", service.budget_mapper.describe_ranges())

    scenarios = [
        UserPreferences(
            location="Bangalore",
            cuisines=["Italian"],
            min_rating=4.0,
            budget_tier=BudgetTier.MEDIUM,
        ),
        UserPreferences(
            location="Banashankari",
            cuisines=["North Indian"],
            min_rating=4.0,
            budget_tier=BudgetTier.LOW,
        ),
        UserPreferences(location="Delhi", cuisines=["Chinese"], min_rating=3.5, budget_tier=BudgetTier.LOW),
    ]

    for prefs in scenarios:
        result = service.filter(restaurants, prefs)
        print(f"\n--- {prefs.location} | {prefs.cuisines} | rating>={prefs.min_rating} | {prefs.budget_tier.value} ---")
        print(f"Matches: {len(result.candidates)} (from {result.total_before_filter})")
        if result.message:
            print(f"Message: {result.message}")
        for item in result.serialized_candidates[:3]:
            line = f"  - {item['name']} ({item['rating']}) INR {item['cost_for_two']}"
            print(line.encode("ascii", errors="replace").decode("ascii"))


if __name__ == "__main__":
    main()
