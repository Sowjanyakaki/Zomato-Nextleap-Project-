"""Pytest configuration and shared fixtures."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from domain.models import BudgetTier, Restaurant, UserPreferences


@pytest.fixture(autouse=True)
def reset_repository():
    """Reset repository singleton between tests."""
    from data.repository import RestaurantRepository

    RestaurantRepository.reset_instance()
    yield
    RestaurantRepository.reset_instance()


@pytest.fixture
def sample_restaurants() -> list[Restaurant]:
    """Diverse restaurants for filter unit tests."""
    return [
        Restaurant(
            id=1,
            name="Italian Bistro",
            city="Bangalore",
            location="Koramangala",
            address="Koramangala, Bangalore",
            cuisines=["Italian", "Pizza"],
            rating=4.5,
            cost_for_two=600,
            votes=500,
        ),
        Restaurant(
            id=2,
            name="Budget Chinese",
            city="Bangalore",
            location="BTM",
            address="BTM, Bangalore",
            cuisines=["Chinese"],
            rating=3.8,
            cost_for_two=300,
            votes=200,
        ),
        Restaurant(
            id=3,
            name="Fine Dining",
            city="Bangalore",
            location="Indiranagar",
            address="Indiranagar, Bangalore",
            cuisines=["North Indian"],
            rating=4.8,
            cost_for_two=1500,
            votes=900,
        ),
        Restaurant(
            id=4,
            name="New Place",
            city="Bangalore",
            location="HSR",
            address="HSR, Bangalore",
            cuisines=["Italian"],
            rating=None,
            cost_for_two=500,
            votes=10,
        ),
        Restaurant(
            id=5,
            name="Banashankari Dhaba",
            city="Bangalore",
            location="Banashankari",
            address="Banashankari, Bangalore",
            cuisines=["North Indian"],
            rating=4.2,
            cost_for_two=450,
            votes=150,
        ),
    ]


@pytest.fixture
def filter_service(sample_restaurants):
    from domain.filter_service import create_filter_service

    return create_filter_service(sample_restaurants)


@pytest.fixture
def bangalore_italian_prefs() -> UserPreferences:
    return UserPreferences(
        location="Bangalore",
        budget_tier=BudgetTier.MEDIUM,
        cuisines=["Italian"],
        min_rating=4.0,
    )
