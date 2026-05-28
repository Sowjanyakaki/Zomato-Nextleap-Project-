"""Tests for LLM prompt construction."""

import json

from domain.models import BudgetTier, UserPreferences
from integration.prompt_builder import PromptBuilder


def test_build_prompt_contains_preferences_and_candidates():
    builder = PromptBuilder()
    prefs = UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        min_rating=4.0,
        budget_tier=BudgetTier.MEDIUM,
        additional_tags=["family-friendly"],
    )
    candidates = [{"name": "Test Bistro", "rating": 4.5, "cuisines": ["Italian"]}]
    system, user = builder.build(prefs, candidates, top_n=3)

    assert "top 3" in system.lower()
    assert "Bangalore" in user
    assert "Italian" in user
    assert "Test Bistro" in user
    assert "family-friendly" in user
    assert "CANDIDATES" in user


def test_build_prompt_retry_suffix():
    builder = PromptBuilder()
    prefs = UserPreferences(location="Bangalore")
    _, user = builder.build(prefs, [], retry=True)
    assert "ONLY valid JSON" in user


def test_candidates_are_valid_json_in_prompt():
    builder = PromptBuilder()
    prefs = UserPreferences(location="BTM")
    candidates = [{"name": "A", "rating": 4.0}]
    _, user = builder.build(prefs, candidates)
    assert '"name": "A"' in user
