"""Tests for the recommendation orchestrator."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.orchestrator import RecommendationOrchestrator
from app.validators import ValidationError
from domain.models import BudgetTier, RecommendationItem, RecommendationResponse, Restaurant, UserPreferences
from integration.llm_client import MockLLMClient


@pytest.fixture
def mock_repository(sample_restaurants):
    repo = MagicMock()
    repo.ensure_loaded.return_value = None
    repo.get_all.return_value = sample_restaurants
    repo.get_cities.return_value = ["Bangalore"]
    return repo


def _mock_llm_for(name: str) -> MagicMock:
    payload = {
        "recommendations": [
            {"restaurant_name": name, "rank": 1, "explanation": "Great match for you."}
        ],
        "summary": "Enjoy your meal!",
    }
    mock = MagicMock(spec=MockLLMClient)
    mock.complete.return_value = json.dumps(payload)
    return mock


def test_get_recommendations_full_pipeline(mock_repository, sample_restaurants):
    mock_llm = _mock_llm_for("Italian Bistro")
    orchestrator = RecommendationOrchestrator(
        repository=mock_repository,
        llm_client=mock_llm,
    )
    prefs = {
        "location": "Bangalore",
        "cuisines": ["Italian"],
        "min_rating": 4.0,
        "budget_tier": "medium",
    }
    response = orchestrator.get_recommendations(prefs)

    assert len(response.recommendations) == 1
    assert response.recommendations[0].restaurant_name == "Italian Bistro"
    assert response.recommendations[0].rating == 4.5
    assert response.summary == "Enjoy your meal!"
    mock_llm.complete.assert_called_once()


def test_empty_location_validation_error(mock_repository):
    orchestrator = RecommendationOrchestrator(repository=mock_repository)
    response = orchestrator.get_recommendations({"location": "  "})
    assert response.recommendations == []
    assert "location" in (response.message or "").lower()
    mock_repository.ensure_loaded.assert_not_called()


def test_zero_candidates_skips_llm(mock_repository, sample_restaurants):
    mock_llm = MagicMock(spec=MockLLMClient)
    orchestrator = RecommendationOrchestrator(repository=mock_repository, llm_client=mock_llm)

    response = orchestrator.get_recommendations(
        {
            "location": "Tokyo",
            "cuisines": [],
            "min_rating": 0,
            "budget_tier": "high",
        }
    )
    assert response.recommendations == []
    assert response.message is not None
    mock_llm.complete.assert_not_called()


def test_dataset_load_error_returns_message():
    repo = MagicMock()
    from data.loader import DatasetLoadError

    repo.ensure_loaded.side_effect = DatasetLoadError("network down")

    orchestrator = RecommendationOrchestrator(repository=repo)
    response = orchestrator.get_recommendations({"location": "Bangalore"})
    assert "dataset" in (response.message or "").lower()
    assert response.recommendations == []


def test_llm_failure_uses_fallback(mock_repository, sample_restaurants):
    failing_llm = MockLLMClient("not valid json {{{")
    orchestrator = RecommendationOrchestrator(
        repository=mock_repository,
        llm_client=failing_llm,
    )
    response = orchestrator.get_recommendations(
        UserPreferences(
            location="Bangalore",
            cuisines=["Italian"],
            min_rating=4.0,
            budget_tier=BudgetTier.MEDIUM,
        )
    )
    assert response.degraded_mode
    assert len(response.recommendations) >= 1


def test_validator_rejects_empty_location():
    from app.validators import PreferenceValidator

    with pytest.raises(ValidationError):
        PreferenceValidator().validate({"location": ""})


def test_validator_clamps_rating():
    from app.validators import PreferenceValidator

    prefs = PreferenceValidator().validate({"location": "Bangalore", "min_rating": 99})
    assert prefs.min_rating == 5.0
