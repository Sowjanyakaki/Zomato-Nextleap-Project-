"""Restaurant repository with lazy load and optional disk cache."""

import logging
import threading
from pathlib import Path

import pandas as pd

from app.config import CACHE_DIR, CACHE_FILENAME, USE_CACHE
from data.loader import DatasetLoadError, load_raw_dataframe
from data.preprocessor import (
    dataframe_to_restaurants,
    preprocess_dataframe,
    restaurants_to_dataframe,
)
from domain.models import PreprocessStats, Restaurant

logger = logging.getLogger(__name__)


class RestaurantRepository:
    """
    Singleton-style repository for preprocessed restaurant data.

    Thread-safe lazy loading with optional Parquet cache (DATA-05, DATA-17).
    """

    _instance: "RestaurantRepository | None" = None
    _lock = threading.Lock()

    def __new__(cls) -> "RestaurantRepository":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._restaurants: list[Restaurant] = []
        self._stats: PreprocessStats | None = None
        self._loaded = False
        self._load_lock = threading.Lock()
        self._initialized = True

    @property
    def cache_path(self) -> Path:
        return CACHE_DIR / CACHE_FILENAME

    def ensure_loaded(self) -> None:
        """Load data from cache or Hugging Face if not already loaded."""
        if self._loaded:
            return
        with self._load_lock:
            if self._loaded:
                return
            self._load()

    def _load(self) -> None:
        if USE_CACHE and self._try_load_cache():
            self._loaded = True
            logger.info("Loaded %d restaurants from cache.", len(self._restaurants))
            return

        try:
            raw_df = load_raw_dataframe()
        except DatasetLoadError:
            raise
        except Exception as exc:
            raise DatasetLoadError(f"Unexpected error loading dataset: {exc}") from exc

        self._restaurants, self._stats = preprocess_dataframe(raw_df)
        if not self._restaurants:
            raise DatasetLoadError("No valid restaurants after preprocessing.")

        if USE_CACHE:
            self._save_cache()

        self._loaded = True
        logger.info("Loaded %d restaurants from Hugging Face.", len(self._restaurants))

    def _try_load_cache(self) -> bool:
        path = self.cache_path
        if not path.exists():
            return False
        try:
            df = pd.read_parquet(path)
            if df.empty:
                logger.warning("Cache file empty; re-downloading.")
                path.unlink(missing_ok=True)
                return False
            self._restaurants = dataframe_to_restaurants(df)
            self._stats = PreprocessStats(
                total_rows=len(self._restaurants),
                final_rows=len(self._restaurants),
            )
            return True
        except Exception as exc:
            logger.warning("Corrupt cache (%s); deleting and re-downloading.", exc)
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return False

    def _save_cache(self) -> None:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            df = restaurants_to_dataframe(self._restaurants)
            df.to_parquet(self.cache_path, index=False)
            logger.info("Saved cache to %s", self.cache_path)
        except OSError as exc:
            logger.warning("Could not write cache (DATA-04): %s", exc)

    def get_all(self) -> list[Restaurant]:
        """Return all restaurants; auto-loads if needed (DATA-18)."""
        self.ensure_loaded()
        return list(self._restaurants)

    def count(self) -> int:
        """Return total restaurant count."""
        self.ensure_loaded()
        return len(self._restaurants)

    def get_stats(self) -> PreprocessStats | None:
        """Return preprocessing stats from last HF load (None if loaded from cache)."""
        self.ensure_loaded()
        return self._stats

    def get_cities(self) -> list[str]:
        """Return sorted unique cities for UI dropdowns."""
        self.ensure_loaded()
        cities = {r.city for r in self._restaurants if r.city}
        return sorted(cities)

    def get_cuisines(self) -> list[str]:
        """Return sorted unique cuisines across all restaurants."""
        self.ensure_loaded()
        cuisines: set[str] = set()
        for r in self._restaurants:
            cuisines.update(r.cuisines)
        return sorted(cuisines)

    @classmethod
    def reset_instance(cls) -> None:
        """Reset singleton (for tests only)."""
        with cls._lock:
            cls._instance = None
