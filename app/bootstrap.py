"""
GPRD - Application startup and initialization.
"""

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from config.settings import settings
from core.logging_config import configure_logging
from database.init_db import initialize_database
from ui.main_window import MainWindow
from ui.styles import APP_STYLE

from loguru import logger


def create_application() -> QApplication:
    """Create and configure the Qt application."""

    app = QApplication(sys.argv)

    app.setApplicationName(settings.app_name)
    app.setApplicationVersion(settings.version)
    app.setOrganizationName("Smaine Chellat UMC 1")

    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLE)

    return app


def main() -> int:
    """Initialize and launch GPRD."""

    app = create_application()

    try:
        configure_logging()

        logger.info("Starting GPRD application.")

        initialize_database()

        window = MainWindow()
        window.show()

        logger.success("GPRD graphical interface launched.")

        return app.exec()

    except Exception as exc:

        logger.exception("GPRD startup failed.")

        QMessageBox.critical(
            None,
            "GPRD - Startup Error",
            f"The application could not start:\n\n{exc}",
        )

        return 1