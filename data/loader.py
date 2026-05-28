"""Load the Zomato dataset from Hugging Face with retry logic."""

import logging
import time

import pandas as pd
from datasets import load_dataset

from app.config import (
    HF_DATASET_NAME,
    HF_DATASET_SPLIT,
    LOADER_MAX_RETRIES,
    LOADER_RETRY_BASE_SECONDS,
)

logger = logging.getLogger(__name__)


class DatasetLoadError(Exception):
    """Raised when the dataset cannot be loaded after all retries."""


def load_raw_dataframe(
    dataset_name: str | None = None,
    split: str | None = None,
    max_retries: int | None = None,
) -> pd.DataFrame:
    """
    Load the raw Zomato dataset from Hugging Face as a pandas DataFrame.

    Retries on transient network failures (DATA-01, DATA-03).
    """
    name = dataset_name or HF_DATASET_NAME
    dataset_split = split or HF_DATASET_SPLIT
    retries = max_retries if max_retries is not None else LOADER_MAX_RETRIES
    last_error: Exception | None = None

    for attempt in range(retries):
        try:
            logger.info(
                "Loading dataset %s (split=%s), attempt %d/%d",
                name,
                dataset_split,
                attempt + 1,
                retries,
            )
            dataset = load_dataset(name, split=dataset_split)
            df = dataset.to_pandas()
            if df.empty:
                raise DatasetLoadError(
                    f"Dataset '{name}' split '{dataset_split}' is empty."
                )
            logger.info("Loaded %d raw rows from Hugging Face.", len(df))
            return df
        except Exception as exc:
            last_error = exc
            logger.warning("Dataset load attempt %d failed: %s", attempt + 1, exc)
            if attempt < retries - 1:
                delay = LOADER_RETRY_BASE_SECONDS * (2**attempt)
                time.sleep(delay)

    raise DatasetLoadError(
        f"Failed to load dataset '{name}' after {retries} attempts. "
        f"Last error: {last_error}. "
        f"See https://huggingface.co/datasets/{name}"
    ) from last_error
