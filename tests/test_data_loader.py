"""Tests for dataset loading and repository."""

from unittest.mock import patch

import pandas as pd
import pytest

from data.loader import DatasetLoadError, load_raw_dataframe
from data.repository import RestaurantRepository
from domain.models import Restaurant


SAMPLE_DF = pd.DataFrame(
    [
        {
            "name": "Jalsa",
            "address": "942, 21st Main Road, 2nd Stage, Banashankari, Bangalore",
            "location": "Banashankari",
            "cuisines": "North Indian, Mughlai, Chinese",
            "rate": "4.1/5",
            "approx_cost(for two people)": "800",
            "votes": 775,
            "rest_type": "Casual Dining",
            "online_order": "Yes",
            "url": "",
            "book_table": "Yes",
            "phone": "",
            "dish_liked": "",
            "reviews_list": "",
            "menu_item": "",
            "listed_in(type)": "",
            "listed_in(city)": "",
        },
        {
            "name": "Spice Hub",
            "address": "100 FC Road, Bengaluru",
            "location": "FC Road",
            "cuisines": "South Indian",
            "rate": "NEW",
            "approx_cost(for two people)": "600",
            "votes": 50,
            "rest_type": "Quick Bites",
            "online_order": "No",
            "url": "",
            "book_table": "No",
            "phone": "",
            "dish_liked": "",
            "reviews_list": "",
            "menu_item": "",
            "listed_in(type)": "",
            "listed_in(city)": "",
        },
    ]
)


@patch("data.loader.load_dataset")
def test_load_raw_dataframe(mock_load_dataset):
    mock_load_dataset.return_value.to_pandas.return_value = SAMPLE_DF
    df = load_raw_dataframe(max_retries=1)
    assert len(df) == 2
    assert "name" in df.columns


@patch("data.loader.load_dataset")
def test_load_raises_after_retries(mock_load_dataset):
    mock_load_dataset.side_effect = ConnectionError("network down")
    with pytest.raises(DatasetLoadError):
        load_raw_dataframe(max_retries=2)


@patch("data.repository.load_raw_dataframe")
def test_repository_load_and_count(mock_load_raw, tmp_path, monkeypatch):
    monkeypatch.setattr("data.repository.CACHE_DIR", tmp_path)
    monkeypatch.setattr("data.repository.USE_CACHE", False)
    mock_load_raw.return_value = SAMPLE_DF

    repo = RestaurantRepository()
    repo.ensure_loaded()

    assert repo.count() == 2
    all_restaurants = repo.get_all()
    assert all(isinstance(r, Restaurant) for r in all_restaurants)
    assert all_restaurants[0].name == "Jalsa"
    assert all_restaurants[0].city == "Bangalore"
    assert all_restaurants[0].rating == 4.1
    assert all_restaurants[0].cost_for_two == 800


@patch("data.repository.load_raw_dataframe")
def test_repository_cache_roundtrip(mock_load_raw, tmp_path, monkeypatch):
    monkeypatch.setattr("data.repository.CACHE_DIR", tmp_path)
    monkeypatch.setattr("data.repository.USE_CACHE", True)

    mock_load_raw.return_value = SAMPLE_DF

    repo1 = RestaurantRepository()
    repo1.ensure_loaded()
    assert repo1.count() == 2

    RestaurantRepository.reset_instance()
    mock_load_raw.reset_mock()

    repo2 = RestaurantRepository()
    repo2.ensure_loaded()
    mock_load_raw.assert_not_called()
    assert repo2.count() == 2


@pytest.mark.integration
def test_repository_loads_real_dataset():
    """Smoke test with real Hugging Face data (slow; run with pytest -m integration)."""
    import os

    if os.getenv("RUN_INTEGRATION_TESTS", "").lower() not in ("1", "true", "yes"):
        pytest.skip("Set RUN_INTEGRATION_TESTS=1 to run Hugging Face integration test")

    repo = RestaurantRepository()
    repo.ensure_loaded()
    restaurants = repo.get_all()

    assert len(restaurants) > 10000
    with_name = sum(1 for r in restaurants if r.name)
    with_cuisine = sum(1 for r in restaurants if r.cuisines)
    with_rating_or_cost = sum(
        1 for r in restaurants if r.rating is not None or r.cost_for_two is not None
    )

    n = len(restaurants)
    assert with_name / n > 0.99
    assert with_cuisine / n > 0.95
    assert with_rating_or_cost / n > 0.80
