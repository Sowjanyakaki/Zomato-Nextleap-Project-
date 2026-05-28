"""Application layer package."""

__all__ = [
    "PreferenceValidator",
    "RecommendationOrchestrator",
    "ValidationError",
]


def __getattr__(name: str):
    if name == "RecommendationOrchestrator":
        from app.orchestrator import RecommendationOrchestrator

        return RecommendationOrchestrator
    if name == "PreferenceValidator":
        from app.validators import PreferenceValidator

        return PreferenceValidator
    if name == "ValidationError":
        from app.validators import ValidationError

        return ValidationError
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
