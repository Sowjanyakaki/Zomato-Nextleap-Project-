"""Data ingestion and repository."""

__all__ = ["RestaurantRepository"]


def __getattr__(name: str):
    if name == "RestaurantRepository":
        from data.repository import RestaurantRepository

        return RestaurantRepository
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
