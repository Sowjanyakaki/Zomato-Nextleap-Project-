"""Unit tests for data preprocessing helpers."""

import pandas as pd

from data.preprocessor import (
    _extract_city_from_address,
    _parse_cost,
    _parse_cuisines,
    _parse_rating,
    preprocess_dataframe,
)


def test_parse_rating_standard():
    assert _parse_rating("4.1/5") == 4.1


def test_parse_rating_new_returns_none():
    assert _parse_rating("NEW") is None


def test_parse_rating_empty_returns_none():
    assert _parse_rating("") is None
    assert _parse_rating(None) is None


def test_parse_cost_numeric():
    assert _parse_cost("800") == 800


def test_parse_cost_with_commas():
    assert _parse_cost("1,200") == 1200


def test_parse_cost_range():
    assert _parse_cost("300-400") == 350


def test_parse_cuisines_multi():
    assert _parse_cuisines("North Indian, Chinese") == ["North Indian", "Chinese"]


def test_city_alias_bengaluru():
    addr = "123 Road, Bengaluru"
    assert _extract_city_from_address(addr) == "Bangalore"


def test_preprocess_small_dataframe():
    df = pd.DataFrame(
        [
            {
                "name": "Test Cafe",
                "address": "1 MG Road, Bangalore",
                "location": "MG Road",
                "cuisines": "Italian, Cafe",
                "rate": "4.5/5",
                "approx_cost(for two people)": "500",
                "votes": 100,
                "rest_type": "Cafe",
                "online_order": "Yes",
            },
            {
                "name": "",
                "address": "Nowhere",
                "location": "X",
                "cuisines": "Indian",
                "rate": "3.0/5",
                "approx_cost(for two people)": "300",
                "votes": 10,
                "rest_type": "",
                "online_order": "No",
            },
        ]
    )
    restaurants, stats = preprocess_dataframe(df)
    assert len(restaurants) == 1
    assert stats.dropped_missing_name == 1
    r = restaurants[0]
    assert r.name == "Test Cafe"
    assert r.city == "Bangalore"
    assert r.rating == 4.5
    assert r.cost_for_two == 500
    assert "Italian" in r.cuisines
