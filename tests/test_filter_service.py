"""Unit tests for restaurant filtering and candidate serialization."""

import pytest

from app.config import MAX_CANDIDATES_FOR_LLM
from domain.filter_service import RestaurantFilterService, create_filter_service, normalize_city_name
from domain.models import BudgetTier, Restaurant, UserPreferences
from domain.serializer import CandidateSerializer


def test_normalize_city_alias():
    assert normalize_city_name("Bengaluru") == "Bangalore"


def test_filter_bangalore_italian_rating_medium(
    filter_service, sample_restaurants, bangalore_italian_prefs
):
    result = filter_service.filter(sample_restaurants, bangalore_italian_prefs)
    assert len(result.candidates) == 1
    assert result.candidates[0].name == "Italian Bistro"
    assert result.candidates[0].rating >= 4.0
    assert "Italian" in result.candidates[0].cuisines


def test_filter_delhi_returns_empty(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="Delhi",
        cuisines=["Chinese"],
        min_rating=3.5,
        budget_tier=BudgetTier.LOW,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    assert result.candidates == []
    assert result.message is not None


def test_filter_invalid_city_returns_empty(filter_service, sample_restaurants):
    prefs = UserPreferences(location="Tokyo", cuisines=[], min_rating=0, budget_tier=BudgetTier.HIGH)
    result = filter_service.filter(sample_restaurants, prefs)
    assert result.candidates == []


def test_filter_by_area_location(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="Banashankari",
        cuisines=[],
        min_rating=0,
        budget_tier=BudgetTier.MEDIUM,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    assert len(result.candidates) == 1
    assert result.candidates[0].name == "Banashankari Dhaba"


def test_filter_empty_cuisines_allows_all(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="Bangalore",
        cuisines=[],
        min_rating=0,
        budget_tier=BudgetTier.MEDIUM,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    assert len(result.candidates) >= 3


def test_filter_min_rating_excludes_null_rating(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        min_rating=4.0,
        budget_tier=BudgetTier.HIGH,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    names = {r.name for r in result.candidates}
    assert "New Place" not in names


def test_filter_min_rating_zero_includes_null_rating(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="HSR",
        cuisines=["Italian"],
        min_rating=0,
        budget_tier=BudgetTier.MEDIUM,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    assert any(r.name == "New Place" for r in result.candidates)


def test_filter_budget_low(filter_service, sample_restaurants):
    prefs = UserPreferences(
        location="Bangalore",
        cuisines=[],
        min_rating=0,
        budget_tier=BudgetTier.LOW,
    )
    result = filter_service.filter(sample_restaurants, prefs)
    for r in result.candidates:
        if r.cost_for_two is not None:
            assert r.cost_for_two <= 400


def test_filter_budget_skipped_when_no_costs():
    restaurants = [
        Restaurant(
            id=1,
            name="No Cost Cafe",
            city="Bangalore",
            location="BTM",
            address="BTM, Bangalore",
            cuisines=["Cafe"],
            rating=4.0,
            cost_for_two=None,
            votes=5,
        )
    ]
    service = create_filter_service(restaurants)
    prefs = UserPreferences(location="Bangalore", budget_tier=BudgetTier.LOW)
    result = service.filter(restaurants, prefs)
    assert result.budget_filter_skipped
    assert len(result.candidates) == 1


def test_serializer_caps_candidates(monkeypatch):
    monkeypatch.setattr("domain.serializer.MAX_CANDIDATES_FOR_LLM", 2)
    restaurants = [
        Restaurant(
            id=i,
            name=f"R{i}",
            city="Bangalore",
            location="X",
            address="X, Bangalore",
            cuisines=[],
            rating=float(i),
            cost_for_two=500,
            votes=i * 10,
        )
        for i in range(5)
    ]
    prefs = UserPreferences(location="Bangalore")
    serialized = CandidateSerializer.serialize(restaurants, prefs)
    assert len(serialized) == 2
    assert serialized[0]["rating"] >= serialized[1]["rating"]


def test_serializer_includes_additional_tags_in_context(sample_restaurants):
    prefs = UserPreferences(
        location="Bangalore",
        additional_tags=["family-friendly", "quick service"],
    )
    ctx = CandidateSerializer.serialize_with_context(sample_restaurants, prefs)
    assert ctx["preferences"]["additional_tags"] == ["family-friendly", "quick service"]


def test_filter_result_has_serialized_candidates(filter_service, bangalore_italian_prefs, sample_restaurants):
    result = filter_service.filter(sample_restaurants, bangalore_italian_prefs)
    assert len(result.serialized_candidates) == 1
    assert result.serialized_candidates[0]["name"] == "Italian Bistro"


def test_user_preferences_normalizes_budget():
    prefs = UserPreferences(location="Bangalore", budget_tier="medium")
    assert prefs.budget_tier == BudgetTier.MEDIUM


def test_user_preferences_invalid_budget_defaults_medium():
    prefs = UserPreferences(location="Bangalore", budget_tier="cheap")
    assert prefs.budget_tier == BudgetTier.MEDIUM


@pytest.mark.integration
def test_filter_with_real_repository():
    import os

    if os.getenv("RUN_INTEGRATION_TESTS", "").lower() not in ("1", "true", "yes"):
        pytest.skip("Set RUN_INTEGRATION_TESTS=1 for repository integration test")

    from data.repository import RestaurantRepository

    repo = RestaurantRepository()
    repo.ensure_loaded()
    service = create_filter_service(repo.get_all())

    prefs = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        min_rating=4.0,
        budget_tier=BudgetTier.MEDIUM,
    )
    result = service.filter(repo.get_all(), prefs)
    assert len(result.candidates) > 0
    assert len(result.serialized_candidates) <= MAX_CANDIDATES_FOR_LLM
    for item in result.serialized_candidates:
        assert "name" in item
        assert "rating" in item
