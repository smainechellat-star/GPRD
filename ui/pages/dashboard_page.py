"""
GPRD - Main dashboard.
"""

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
)

from database.session import get_session
from database.models import PetrographicImage, BibliographicReference
from services.project_service import ProjectService
from services.sample_service import SampleService


class DashboardPage(QWidget):
    """Main GPRD dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.init_ui()
        self.refresh_statistics()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 25, 28, 25)
        main_layout.setSpacing(22)

        # Welcome section
        welcome_title = QLabel("Welcome to GPRD")
        welcome_title.setObjectName("WelcomeTitle")

        welcome_text = QLabel(
            "Geological Petrographic Reference Database"
        )
        welcome_text.setObjectName("BodyText")

        main_layout.addWidget(welcome_title)
        main_layout.addWidget(welcome_text)

        # Statistics cards
        cards_layout = QGridLayout()
        cards_layout.setSpacing(16)

        self.projects_value = QLabel("0")
        self.samples_value = QLabel("0")

        self.projects_card = self.create_stat_card(
            "Geological Projects",
            self.projects_value,
        )

        self.samples_card = self.create_stat_card(
            "Registered Samples",
            self.samples_value,
        )

        self.images_value = QLabel("0")
        self.images_card = self.create_stat_card(
            "Petrographic Images",
            self.images_value,
        )

        self.references_value = QLabel("0")
        self.references_card = self.create_stat_card(
            "Scientific References",
            self.references_value,
        )

        cards_layout.addWidget(self.projects_card, 0, 0)
        cards_layout.addWidget(self.samples_card, 0, 1)
        cards_layout.addWidget(self.images_card, 1, 0)
        cards_layout.addWidget(self.references_card, 1, 1)

        main_layout.addLayout(cards_layout)

        # Information section
        info_frame = QFrame()
        info_frame.setStyleSheet(
            """
            QFrame {
                background-color: white;
                border: 1px solid #E0E7EF;
                border-radius: 10px;
            }
            """
        )

        info_layout = QVBoxLayout(info_frame)
        info_layout.setContentsMargins(20, 18, 20, 18)

        info_title = QLabel("GPRD Development")
        info_title.setObjectName("WelcomeTitle")

        info_text = QLabel(
            "The initial project and sample management modules "
            "are operational.\n\n"
            "Upcoming modules will include:\n"
            "• Geological reference library\n"
            "• Paired PPL/XPL image workstation\n"
            "• Mineral and component identification\n"
            "• Carbonate and siliciclastic classification\n"
            "• Diagenetic and depositional environment analysis\n"
            "• Stratigraphic evolution and reporting"
        )

        info_text.setObjectName("BodyText")
        info_text.setWordWrap(True)

        info_layout.addWidget(info_title)
        info_layout.addWidget(info_text)

        main_layout.addWidget(info_frame)
        main_layout.addStretch()

    @staticmethod
    def create_stat_card(title: str, value_label: QLabel) -> QFrame:
        """Create a dashboard statistics card."""

        card = QFrame()
        card.setObjectName("StatCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)

        title_label = QLabel(title)
        title_label.setObjectName("StatTitle")

        value_label.setObjectName("StatValue")

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        return card

    def refresh_statistics(self):
        """Load current statistics from the database."""
        with get_session() as session:
            project_service = ProjectService(session)
            sample_service = SampleService(session)

            project_count = project_service.count_projects()
            sample_count = sample_service.count_samples()
            
            # Query the actual counts for images and references
            image_count = session.query(PetrographicImage).count()
            ref_count = session.query(BibliographicReference).count()

        self.projects_value.setText(str(project_count))
        self.samples_value.setText(str(sample_count))
        self.images_value.setText(str(image_count))
        self.references_value.setText(str(ref_count))