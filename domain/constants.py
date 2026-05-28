"""Shared constants for domain and data layers."""

# City aliases for filtering and preprocessing (DATA-15)
CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bangalore",
    "banglore": "Bangalore",
    "bengalore": "Bangalore",
    "btm bangalore": "Bangalore",
    "bangalore": "Bangalore",
}

BANGALORE_MARKERS = ("bangalore", "bengaluru", "banglore", "bengalore", "btm bangalore")

DEFAULT_CITY = "Bangalore"
