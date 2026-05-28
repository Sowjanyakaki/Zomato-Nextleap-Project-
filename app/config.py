"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Dataset
HF_DATASET_NAME: str = os.getenv(
    "HF_DATASET_NAME", "ManikaSaini/zomato-restaurant-recommendation"
)
HF_DATASET_SPLIT: str = os.getenv("HF_DATASET_SPLIT", "train")
CACHE_DIR: Path = Path(os.getenv("CACHE_DIR", str(PROJECT_ROOT / "cache")))
CACHE_FILENAME: str = os.getenv("CACHE_FILENAME", "restaurants.parquet")
USE_CACHE: bool = os.getenv("USE_CACHE", "true").lower() in ("true", "1", "yes")
LOADER_MAX_RETRIES: int = int(os.getenv("LOADER_MAX_RETRIES", "3"))
LOADER_RETRY_BASE_SECONDS: float = float(os.getenv("LOADER_RETRY_BASE_SECONDS", "2.0"))

# Filtering & output
MAX_CANDIDATES_FOR_LLM: int = int(os.getenv("MAX_CANDIDATES_FOR_LLM", "30"))
TOP_N_RECOMMENDATIONS: int = int(os.getenv("TOP_N_RECOMMENDATIONS", "5"))

# LLM (Groq)
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq").lower()
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
LLM_MAX_RETRIES: int = int(os.getenv("LLM_MAX_RETRIES", "3"))
LLM_RETRY_BASE_SECONDS: float = float(os.getenv("LLM_RETRY_BASE_SECONDS", "2.0"))
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))
