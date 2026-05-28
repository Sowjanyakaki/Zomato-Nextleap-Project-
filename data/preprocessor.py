"""Clean and normalize raw Zomato dataset rows into Restaurant models."""

import logging
import re
from typing import Any

import pandas as pd

from domain.constants import BANGALORE_MARKERS, CITY_ALIASES, DEFAULT_CITY
from domain.models import PreprocessStats, Restaurant

logger = logging.getLogger(__name__)

COST_COLUMN = "approx_cost(for two people)"
RATE_COLUMN = "rate"


def _strip_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _parse_rating(rate_value: Any) -> float | None:
    """Parse rating from formats like '4.1/5', '4.1', or skip 'NEW' (DATA-10)."""
    text = _strip_text(rate_value)
    if not text or text.upper() == "NEW" or text == "-":
        return None
    match = re.search(r"(\d+\.?\d*)", text)
    if not match:
        return None
    rating = float(match.group(1))
    if rating > 5.0 and "/5" not in text:
        return None
    return min(rating, 5.0)


def _parse_cost(cost_value: Any) -> int | None:
    """Parse cost from numeric string or range like '300-400' (DATA-11)."""
    text = _strip_text(cost_value).replace(",", "")
    if not text:
        return None
    range_match = re.match(r"(\d+)\s*-\s*(\d+)", text)
    if range_match:
        low, high = int(range_match.group(1)), int(range_match.group(2))
        return (low + high) // 2
    digits = re.sub(r"[^\d]", "", text)
    if not digits:
        return None
    return int(digits)


def _parse_cuisines(cuisines_value: Any) -> list[str]:
    """Split multi-cuisine strings (DATA-13)."""
    text = _strip_text(cuisines_value)
    if not text:
        return []
    parts = re.split(r"[,/;]", text)
    return [p.strip() for p in parts if p.strip()]


def _extract_city_from_address(address: str, location: str = "") -> str:
    """
    Extract city from address and location text.

    Scans full text for Bangalore markers first (most rows). Falls back to
    last address segment with alias normalization, then DEFAULT_CITY for this
    Bangalore-focused dataset.
    """
    combined = f"{address} {location}".lower()
    if any(marker in combined for marker in BANGALORE_MARKERS):
        return "Bangalore"

    if not address:
        return DEFAULT_CITY

    parts = [p.strip() for p in address.split(",") if p.strip()]
    if not parts:
        return DEFAULT_CITY

    raw_city = parts[-1]
    if raw_city.lower() in CITY_ALIASES:
        return CITY_ALIASES[raw_city.lower()]

    # Last segment is often a locality (e.g. Whitefield), not a separate city.
    return DEFAULT_CITY


def _parse_online_order(value: Any) -> bool | None:
    text = _strip_text(value).lower()
    if text == "yes":
        return True
    if text == "no":
        return False
    return None


def preprocess_dataframe(df: pd.DataFrame) -> tuple[list[Restaurant], PreprocessStats]:
    """
    Transform raw Hugging Face rows into validated Restaurant entities.

    Drops rows with missing names (DATA-09). Keeps rows without rating/cost
    for downstream filtering flexibility.
    """
    stats = PreprocessStats(total_rows=len(df))
    restaurants: list[Restaurant] = []
    seen_keys: set[tuple[str, str, str]] = set()

    required_columns = {"name", "address", "location", "cuisines", RATE_COLUMN, COST_COLUMN, "votes"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(
            f"Dataset schema missing columns: {sorted(missing)}. "
            f"Available: {sorted(df.columns)}"
        )

    for row_num, (_, row) in enumerate(df.iterrows()):
        name = _strip_text(row.get("name"))
        if not name:
            stats.dropped_missing_name += 1
            continue

        address = _strip_text(row.get("address"))
        location = _strip_text(row.get("location")) or "Unknown"
        city = _extract_city_from_address(address, location)

        rating = _parse_rating(row.get(RATE_COLUMN))
        if rating is None:
            stats.rows_without_rating += 1

        cost = _parse_cost(row.get(COST_COLUMN))
        if cost is None:
            stats.rows_without_cost += 1

        cuisines = _parse_cuisines(row.get("cuisines"))
        votes = int(row.get("votes", 0) or 0)

        dedupe_key = (name.lower(), city.lower(), location.lower())
        if dedupe_key in seen_keys:
            stats.dropped_invalid_rows += 1
            continue
        seen_keys.add(dedupe_key)

        try:
            restaurant = Restaurant(
                id=row_num,
                name=name,
                city=city,
                location=location,
                address=address,
                cuisines=cuisines,
                rating=rating,
                cost_for_two=cost,
                votes=votes,
                rest_type=_strip_text(row.get("rest_type")) or None,
                online_order=_parse_online_order(row.get("online_order")),
            )
            restaurants.append(restaurant)
        except Exception:
            stats.dropped_invalid_rows += 1
            logger.debug("Skipped invalid row at index %s", idx, exc_info=True)

    stats.final_rows = len(restaurants)
    logger.info(
        "Preprocessed %d restaurants (dropped %d, %.2f%%)",
        stats.final_rows,
        stats.dropped_total,
        stats.dropped_pct,
    )
    return restaurants, stats


def restaurants_to_dataframe(restaurants: list[Restaurant]) -> pd.DataFrame:
    """Serialize Restaurant list for Parquet cache."""
    records = []
    for r in restaurants:
        records.append(
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "location": r.location,
                "address": r.address,
                "cuisines": "|".join(r.cuisines),
                "rating": r.rating,
                "cost_for_two": r.cost_for_two,
                "votes": r.votes,
                "rest_type": r.rest_type,
                "online_order": r.online_order,
            }
        )
    return pd.DataFrame(records)


def dataframe_to_restaurants(df: pd.DataFrame) -> list[Restaurant]:
    """Deserialize Restaurant list from Parquet cache."""
    restaurants: list[Restaurant] = []
    for _, row in df.iterrows():
        cuisines_raw = row.get("cuisines", "")
        cuisines = (
            [c.strip() for c in str(cuisines_raw).split("|") if c.strip()]
            if pd.notna(cuisines_raw) and cuisines_raw
            else []
        )
        rating = row.get("rating")
        cost = row.get("cost_for_two")
        restaurants.append(
            Restaurant(
                id=int(row["id"]),
                name=str(row["name"]),
                city=str(row["city"]),
                location=str(row["location"]),
                address=str(row["address"]),
                cuisines=cuisines,
                rating=float(rating) if pd.notna(rating) else None,
                cost_for_two=int(cost) if pd.notna(cost) else None,
                votes=int(row.get("votes", 0)),
                rest_type=str(row["rest_type"]) if pd.notna(row.get("rest_type")) else None,
                online_order=(
                    bool(row["online_order"])
                    if pd.notna(row.get("online_order"))
                    else None
                ),
            )
        )
    return restaurants
