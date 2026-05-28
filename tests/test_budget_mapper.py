"""Unit tests for budget tier mapping."""

from domain.budget_mapper import BudgetMapper, CostRange
from domain.models import BudgetTier, Restaurant


def test_default_ranges_documented():
    mapper = BudgetMapper()
    assert mapper.low_range == CostRange(0, 400)
    assert mapper.medium_range.min_cost == 401
    assert mapper.high_range.min_cost == 701


def test_low_tier_contains_cheap_cost():
    mapper = BudgetMapper()
    assert mapper.get_range(BudgetTier.LOW).contains(300)
    assert not mapper.get_range(BudgetTier.LOW).contains(800)


def test_medium_tier_boundary_inclusive():
    mapper = BudgetMapper()
    medium = mapper.get_range(BudgetTier.MEDIUM)
    assert medium.contains(401)
    assert medium.contains(700)
    assert not medium.contains(400)


def test_fit_from_restaurants_percentiles():
    restaurants = [
        Restaurant(
            id=i,
            name=f"R{i}",
            city="Bangalore",
            location="X",
            address="X, Bangalore",
            cuisines=["Indian"],
            cost_for_two=cost,
            votes=1,
        )
        for i, cost in enumerate([100, 200, 300, 400, 500, 600, 700, 800, 900, 1000])
    ]
    mapper = BudgetMapper()
    mapper.fit_from_restaurants(restaurants)
    assert mapper.is_fitted
    assert mapper.get_range(BudgetTier.LOW).max_cost < mapper.get_range(BudgetTier.MEDIUM).min_cost


def test_fit_skipped_with_few_costs():
    restaurants = [
        Restaurant(
            id=1,
            name="R",
            city="Bangalore",
            location="X",
            address="X, Bangalore",
            cuisines=[],
            cost_for_two=500,
            votes=1,
        )
    ]
    mapper = BudgetMapper()
    mapper.fit_from_restaurants(restaurants)
    assert not mapper.is_fitted
