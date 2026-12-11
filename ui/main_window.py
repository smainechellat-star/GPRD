"""
GPRD - Main application window.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget,
)

from database.session import SessionLocal

from ui.pages.dashboard_page import DashboardPage
from ui.pages.projects_page import ProjectsPage
from ui.pages.samples_page import SamplesPage
from ui.pages.image_manager_page import ImageManagerPage
from ui.pages.reference_page import ReferencePage
from ui.pages.petrographic_analysis_page import PetrographicAnalysisPage
from ui.pages.depositional_environment_page import DepositionalEnvironmentPage
from ui.pages.stratigraphy_page import StratigraphyPage
from ui.pages.reports_page import ReportsPage

# Import the new dialog
from ui.dialogs.about_dialog import AboutDialog


class MainWindow(QMainWindow):
    """Main GPRD desktop window."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle("GPRD - Geological Petrographic Reference Database")
        self.resize(1250, 800)
        self.setMinimumSize(950, 650)

        self.session = SessionLocal()

        self.navigation_buttons = []
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        central_widget.setObjectName("MainCentralWidget")
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = self.create_sidebar()

        content_area = QFrame()
        content_area.setObjectName("ContentArea")
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.header = self.create_header()
        self.pages = QStackedWidget()

        # Instantiate pages
        self.dashboard_page = DashboardPage()
        self.projects_page = ProjectsPage()
        self.samples_page = SamplesPage()
        self.image_manager_page = ImageManagerPage(self.session)
        self.reference_page = ReferencePage(self.session)
        self.analysis_page = PetrographicAnalysisPage()
        self.depositional_page = DepositionalEnvironmentPage()
        self.stratigraphy_page = StratigraphyPage()
        self.reports_page = ReportsPage(self.session)

        # Add to stack
        self.pages.addWidget(self.dashboard_page)        # 0
        self.pages.addWidget(self.projects_page)         # 1
        self.pages.addWidget(self.samples_page)          # 2
        self.pages.addWidget(self.image_manager_page)    # 3
        self.pages.addWidget(self.reference_page)        # 4
        self.pages.addWidget(self.analysis_page)         # 5
        self.pages.addWidget(self.depositional_page)     # 6
        self.pages.addWidget(self.stratigraphy_page)     # 7
        self.pages.addWidget(self.reports_page)          # 8

        content_layout.addWidget(self.header)
        content_layout.addWidget(self.pages)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(content_area, 1)

        self.show_page(0)

    def create_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(245)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 25, 16, 20)
        layout.setSpacing(10)

        app_title = QLabel("GPRD")
        app_title.setObjectName("AppTitle")
        subtitle = QLabel("GEOLOGICAL PETROGRAPHIC\nREFERENCE DATABASE")
        subtitle.setObjectName("AppSubtitle")

        layout.addWidget(app_title)
        layout.addWidget(subtitle)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("background-color: #38516D; border: none; max-height: 1px;")
        layout.addSpacing(12)
        layout.addWidget(separator)
        layout.addSpacing(15)

        # Active navigation
        self.add_navigation_button(layout, "Dashboard", 0)
        self.add_navigation_button(layout, "Geological Projects", 1)
        self.add_navigation_button(layout, "Geological Samples", 2)
        self.add_navigation_button(layout, "Image Manager", 3)
        self.add_navigation_button(layout, "Reference Library", 4)
        self.add_navigation_button(layout, "Petrographic Analysis", 5)
        self.add_navigation_button(layout, "Depositional Environment", 6)
        self.add_navigation_button(layout, "Stratigraphic Analysis", 7)
        self.add_navigation_button(layout, "Report Generator", 8)

        layout.addSpacing(20)
        layout.addStretch()

        # About Button added above the version label
        btn_about = QPushButton("ℹ️ About GPRD")
        btn_about.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_about.setStyleSheet(
            "background: transparent; color: #AFC0D2; border: none; text-align: left; padding: 5px; font-size: 10pt;"
        )
        btn_about.clicked.connect(self._show_about_dialog)
        layout.addWidget(btn_about)

        version_label = QLabel("GPRD Version 0.1.0")
        version_label.setStyleSheet(
            "color: #AFC0D2; background: transparent; font-size: 8pt;"
        )
        layout.addWidget(version_label)
        return sidebar

    def _show_about_dialog(self):
        dlg = AboutDialog(self)
        dlg.exec()

    def add_navigation_button(self, layout, label, page_index):
        button = QPushButton(label)
        button.setObjectName("NavigationButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(
            lambda checked=False, index=page_index: self.show_page(index)
        )
        layout.addWidget(button)
        self.navigation_buttons.append(button)

    def create_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("ContentHeader")
        header.setFixedHeight(65)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(25, 0, 25, 0)

        self.header_title = QLabel("Dashboard")
        self.header_title.setObjectName("HeaderTitle")
        layout.addWidget(self.header_title)
        layout.addStretch()

        # Updated to the copyright text
        institution = QLabel("Copyright (c) 2026 CHELLAT Smaine")
        institution.setObjectName("InstitutionLabel")
        layout.addWidget(institution)
        return header

    def show_page(self, index: int):
        if index < 0 or index >= self.pages.count():
            return
        self.pages.setCurrentIndex(index)

        titles = [
            "Dashboard",
            "Geological Projects",
            "Geological Samples",
            "Petrographic Image Manager",
            "Reference Library",
            "Petrographic Analysis",
            "Depositional Environment",
            "Stratigraphic Analysis",
            "Report Generator",
        ]
        self.header_title.setText(titles[index])

        for bi, b in enumerate(self.navigation_buttons):
            b.setChecked(bi == index)

        if index == 0:
            self.dashboard_page.refresh_statistics()
        elif index == 1:
            self.projects_page.refresh_data()
        elif index == 2 and hasattr(self.samples_page, "refresh_data"):
            self.samples_page.refresh_data()
        elif index == 3 and hasattr(self.image_manager_page, "refresh_data"):
            self.image_manager_page.refresh_data()
        elif index == 4 and hasattr(self.reference_page, "refresh_data"):
            self.reference_page.refresh_data()
        elif index == 5 and hasattr(self.analysis_page, "refresh_data"):
            self.analysis_page.refresh_data()
        elif index == 6 and hasattr(self.depositional_page, "refresh_data"):
            self.depositional_page.refresh_data()
        elif index == 7 and hasattr(self.stratigraphy_page, "refresh_data"):
            self.stratigraphy_page.refresh_data()
        elif index == 8 and hasattr(self.reports_page, "refresh_data"):
            self.reports_page.refresh_data()

    def closeEvent(self, event):
        try:
            self.session.close()
        except Exception:
            pass
        super().closeEvent(event)