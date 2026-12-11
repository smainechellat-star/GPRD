"""
GPRD - Logging configuration.

Centralized application logging using Loguru.
"""

import sys
from pathlib import Path

from loguru import logger

from config.paths import paths
from config.settings import settings


def configure_logging() -> None:
    """Configure console and rotating file logging."""

    paths.log_root.mkdir(parents=True, exist_ok=True)

    logger.remove()

    log_file = paths.log_root / "gprd.log"

    logger.add(
        sys.stderr,
        level=settings.log_level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> "
            "- <level>{message}</level>"
        ),
        colorize=True,
    )

    logger.add(
        str(log_file),
        level=settings.log_level.upper(),
        rotation="10 MB",
        retention="10 days",
        compression="zip",
        encoding="utf-8",
    )

    logger.info("GPRD logging initialized.")