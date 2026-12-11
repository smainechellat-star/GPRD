"""
GPRD - Geological Petrographic Reference Database
Central application settings.
"""

from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


# ---------------------------------------------------------
# Application information
# ---------------------------------------------------------

APP_NAME = "GPRD"

APP_FULL_NAME = "Geological Petrographic Reference Database"

APP_SUBTITLE = (
    "An AI-Assisted Platform for Sedimentary Rock Identification, "
    "Petrographic Classification and Depositional Environment Interpretation"
)

APP_VERSION = "0.1.0"

APP_AUTHOR = "Smaine Chellat"

APP_INSTITUTION = "University Constantine 1, Algeria"


# ---------------------------------------------------------
# Environment configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)


def _get_bool(value: str | None, default: bool = False) -> bool:
    """Convert an environment variable into a Boolean value."""

    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "on"}


# ---------------------------------------------------------
# Application settings
# ---------------------------------------------------------

@dataclass(frozen=True)
class AppSettings:
    """Central configuration for GPRD."""

    app_name: str = APP_NAME
    version: str = APP_VERSION

    environment: str = os.getenv("GPRD_ENV", "development")

    debug: bool = _get_bool(
        os.getenv("GPRD_DEBUG"),
        default=True,
    )

    language: str = os.getenv("GPRD_LANGUAGE", "en")

    database_echo: bool = _get_bool(
        os.getenv("GPRD_DATABASE_ECHO"),
        default=False,
    )

    database_name: str = os.getenv(
        "GPRD_DATABASE_NAME",
        "gprd.db",
    )

    log_level: str = os.getenv(
        "GPRD_LOG_LEVEL",
        "INFO",
    )

    max_image_size_mb: int = int(
        os.getenv("GPRD_MAX_IMAGE_SIZE_MB", "100")
    )

    supported_image_formats: tuple[str, ...] = (
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",
        ".bmp",
    )


# ---------------------------------------------------------
# Global settings instance
# ---------------------------------------------------------

settings = AppSettings()