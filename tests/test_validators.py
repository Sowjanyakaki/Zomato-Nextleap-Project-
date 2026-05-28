"""Tests for preference validation."""

import pytest

from app.validators import PreferenceValidator, ValidationError
from domain.models import BudgetTier


def test_valid_preferences():
    prefs = PreferenceValidator().validate(
        {
            "location": "bangalore",
            "budget": "high",
            "cuisines": "italian, chinese",
            "min_rating": 4.5,
            "additional": "family-friendly, quick service",
        }
    )
    assert prefs.location == "Bangalore"
    assert prefs.budget_tier == BudgetTier.HIGH
    assert prefs.cuisines == ["Italian", "Chinese"]
    assert prefs.additional_tags == ["family-friendly", "quick service"]


def test_empty_cuisines_allowed():
    prefs = PreferenceValidator().validate({"location": "BTM"})
    assert prefs.cuisines == []


def test_invalid_budget_defaults_medium():
    prefs = PreferenceValidator().validate({"location": "Bangalore", "budget": "cheap"})
    assert prefs.budget_tier == BudgetTier.MEDIUM


def test_sanitize_newlines_in_tags():
    prefs = PreferenceValidator().validate(
        {"location": "Bangalore", "additional_tags": "family\nfriendly"}
    )
    assert prefs.additional_tags == ["family friendly"]
