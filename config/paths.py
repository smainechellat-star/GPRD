"""
GPRD - Application directory management.

User data is stored separately from the application source code.
This protects geological projects and scientific data during updates.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir, user_log_dir

from config.settings import APP_NAME, PROJECT_ROOT


# ---------------------------------------------------------
# Application directories
# ---------------------------------------------------------

def get_data_root() -> Path:
    """
    Return the main GPRD data directory.

    Users can override the default location through
    the GPRD_DATA_DIR environment variable.
    """

    custom_path = os.getenv("GPRD_DATA_DIR")

    if custom_path:
        return Path(custom_path).expanduser().resolve()

    return Path(
        user_data_dir(APP_NAME, appauthor=False)
    )


def get_log_root() -> Path:
    """Return the application log directory."""

    return Path(
        user_log_dir(APP_NAME, appauthor=False)
    )


# ---------------------------------------------------------
# Directory structure
# ---------------------------------------------------------

@dataclass(frozen=True)
class AppPaths:
    """Central access to all GPRD directories."""

    project_root: Path
    data_root: Path
    log_root: Path

    database_dir: Path
    projects_dir: Path
    samples_dir: Path

    images_dir: Path
    references_dir: Path

    exports_dir: Path
    reports_dir: Path

    models_dir: Path
    cache_dir: Path
    backups_dir: Path

    @property
    def database_file(self) -> Path:
        """SQLite database location."""

        from config.settings import settings

        return self.database_dir / settings.database_name


# ---------------------------------------------------------
# Create directory configuration
# ---------------------------------------------------------

def build_paths() -> AppPaths:
    """Build the complete application directory structure."""

    data_root = get_data_root()
    log_root = get_log_root()

    return AppPaths(
        project_root=PROJECT_ROOT,
        data_root=data_root,
        log_root=log_root,

        database_dir=data_root / "database",

        projects_dir=data_root / "projects",
        samples_dir=data_root / "samples",

        images_dir=data_root / "images",
        references_dir=data_root / "references",

        exports_dir=data_root / "exports",
        reports_dir=data_root / "reports",

        models_dir=data_root / "models",
        cache_dir=data_root / "cache",
        backups_dir=data_root / "backups",
    )


# ---------------------------------------------------------
# Initialize directories
# ---------------------------------------------------------

def ensure_directories(paths: AppPaths) -> None:
    """
    Create all required application directories.

    Existing directories and their contents are preserved.
    """

    directories = (
        paths.data_root,
        paths.log_root,
        paths.database_dir,
        paths.projects_dir,
        paths.samples_dir,
        paths.images_dir,
        paths.references_dir,
        paths.exports_dir,
        paths.reports_dir,
        paths.models_dir,
        paths.cache_dir,
        paths.backups_dir,
    )

    for directory in directories:
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )


# ---------------------------------------------------------
# Global paths instance
# ---------------------------------------------------------

paths = build_paths()