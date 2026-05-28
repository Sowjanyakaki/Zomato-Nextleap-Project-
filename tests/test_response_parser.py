"""Tests for LLM response parsing and fallback."""

import pytest

from domain.models import BudgetTier, Restaurant, UserPreferences
from integration.llm_client import MockLLMClient
from integration.recommendation_engine import RecommendationEngine
from integration.response_parser import ParseError, ResponseParser, extract_json


@pytest.fixture
def candidates() -> list[Restaurant]:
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
    ]


@pytest.fixture
def preferences() -> UserPreferences:
    return UserPreferences(
        location="Bangalore",
        cuisines=["Italian"],
        budget_tier=BudgetTier.MEDIUM,
    )


def test_extract_json_from_fenced_response():
    raw = '```json\n{"recommendations": [], "summary": "ok"}\n```'
    assert '"recommendations"' in extract_json(raw)


def test_parse_valid_llm_response(candidates, preferences):
    raw = """
    {
      "recommendations": [
        {"restaurant_name": "Italian Bistro", "rank": 1, "explanation": "Perfect Italian match."}
      ],
      "summary": "Great Italian options."
    }
    """
    result = ResponseParser().parse(raw, candidates, preferences)
    assert len(result.recommendations) == 1
    assert result.recommendations[0].restaurant_name == "Italian Bistro"
    assert result.recommendations[0].rating == 4.5
    assert result.recommendations[0].estimated_cost == 600
    assert result.recommendations[0].cuisine == "Italian, Pizza"
    assert result.summary == "Great Italian options."
    assert not result.degraded_mode


def test_parse_drops_hallucinated_restaurant(candidates, preferences):
    raw = """
    {
      "recommendations": [
        {"restaurant_name": "Fake Place", "rank": 1, "explanation": "Nope."},
        {"restaurant_name": "Italian Bistro", "rank": 2, "explanation": "Yes."}
      ]
    }
    """
    result = ResponseParser().parse(raw, candidates, preferences)
    assert len(result.recommendations) == 1
    assert result.recommendations[0].restaurant_name == "Italian Bistro"


def test_parse_ignores_llm_rating_in_json(candidates, preferences):
    raw = """
    {
      "recommendations": [
        {"restaurant_name": "Italian Bistro", "rank": 1, "explanation": "Test.", "rating": 1.0}
      ]
    }
    """
    result = ResponseParser().parse(raw, candidates, preferences)
    assert result.recommendations[0].rating == 4.5


def test_parse_invalid_json_raises():
    with pytest.raises(ParseError):
        ResponseParser().parse("not json", [], UserPreferences(location="X"))


def test_parse_empty_recommendations_raises(candidates, preferences):
    raw = '{"recommendations": []}'
    with pytest.raises(ParseError):
        ResponseParser().parse(raw, candidates, preferences)


def test_fallback_ranking(candidates, preferences):
    result = ResponseParser().fallback(candidates, preferences, top_n=2)
    assert result.degraded_mode
    assert len(result.recommendations) == 2
    assert result.recommendations[0].restaurant_name == "Italian Bistro"
    assert result.recommendations[0].rank == 1


def test_engine_with_mock_client(candidates, preferences):
    mock = MockLLMClient(
        '{"recommendations": [{"restaurant_name": "Italian Bistro", "rank": 1, '
        '"explanation": "AI pick."}], "summary": "Enjoy!"}'
    )
    engine = RecommendationEngine(llm_client=mock)
    result = engine.recommend(preferences, candidates)
    assert len(result.recommendations) == 1
    assert result.recommendations[0].explanation == "AI pick."


def test_engine_fallback_on_bad_json(candidates, preferences):
    mock = MockLLMClient("<<<not json>>>")
    engine = RecommendationEngine(llm_client=mock)
    result = engine.recommend(preferences, candidates)
    assert result.degraded_mode
    assert len(result.recommendations) >= 1
