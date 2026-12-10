"""Application configuration for the FAIRS educational backend."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def get_cors_origins() -> List[str]:
    """Return configured CORS origins from CORS_ORIGINS env var or safe local defaults."""
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if not raw:
        return DEFAULT_CORS_ORIGINS
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def get_database_path() -> Path:
    """Resolve the SQLite database file path."""
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if raw_url.startswith("sqlite:///"):
        rel_or_abs = raw_url.removeprefix("sqlite:///")
        candidate = Path(rel_or_abs)
        if not candidate.is_absolute():
            return (BACKEND_DIR / candidate).resolve()
        return candidate
    return (BACKEND_DIR / "data" / "fairs.db").resolve()


APP_NAME = os.getenv("APP_NAME", "Fairs: Discrimination-Free AI Hiring API")
APP_VERSION = "1.0.0"
SEED_DATA_PATH = BACKEND_DIR / "data" / "seed_data.json"
ML_RANDOM_SEED = int(os.getenv("ML_RANDOM_SEED", "42"))
ML_SAMPLE_SIZE = int(os.getenv("ML_SAMPLE_SIZE", "600"))
