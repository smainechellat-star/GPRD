
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QTextEdit,
    QComboBox,
    QPushButton,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QDialog,
    QMessageBox,
    QAbstractItemView,
)

from database.session import get_session
from services.project_service import ProjectService


# ============================================================
# PROJECT REGISTRATION AND EDITING DIALOG
# ============================================================

class ProjectDialog(QDialog):
    """Dialog used to register or edit a geological project."""

    def __init__(self, project=None, parent=None):
        super().__init__(parent)

        self.project = project
        self.project_data = None

        self.setWindowTitle(
            "Edit Geological Project"
            if project
            else "Register Geological Project"
        )
        self.setMinimumWidth(600)
        self.setMinimumHeight(650)

        self._apply_dialog_style()
        self._build_ui()

        if project:
            self._populate_fields()

    def _apply_dialog_style(self):
        """Apply explicit high-contrast styling to the dialog."""

        self.setStyleSheet("""
            QDialog {
                background-color: #F4F6F9;
                color: #202B3C;
            }

            QLabel {
                color: #202B3C;
                background-color: transparent;
                font-size: 12px;
                font-weight: 600;
            }

            QLineEdit, QTextEdit, QComboBox {
                background-color: #FFFFFF;
                color: #202B3C;
                border: 1px solid #B8C4D1;
                border-radius: 5px;
                padding: 7px;
                font-size: 12px;
                selection-background-color: #2878C7;
                selection-color: #FFFFFF;
            }

            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
                border: 2px solid #2878C7;
            }

            QComboBox QAbstractItemView {
                background-color: #FFFFFF;
                color: #202B3C;
                selection-background-color: #2878C7;
                selection-color: #FFFFFF;
            }

            QPushButton {
                background-color: #E3EAF2;
                color: #202B3C;
                border: 1px solid #B8C4D1;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #D2DFED;
            }

            QPushButton:default {
                background-color: #2468A8;
                color: #FFFFFF;
                border: none;
            }

            QPushButton:default:hover {
                background-color: #18558F;
            }
        """)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel(
            "Project Information"
        )
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #23364D;"
        )
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter
        )

        # Basic information
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("Example: GPRD-2026-001")

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Enter the project name")

        self.study_area_edit = QLineEdit()
        self.study_area_edit.setPlaceholderText(
            "Example: Constantine Basin, Algeria"
        )

        self.investigator_edit = QLineEdit()
        self.investigator_edit.setPlaceholderText(
            "Principal investigator's name"
        )

        self.institution_edit = QLineEdit()
        self.institution_edit.setPlaceholderText(
            "University or research institution"
        )

        # Project status
        self.status_combo = QComboBox()
        self.status_combo.addItems([
            "Active",
            "Completed",
            "Suspended",
            "Archived",
        ])

        # Project dates
        self.start_date_edit = QLineEdit()
        self.start_date_edit.setPlaceholderText(
            "YYYY-MM-DD (optional)"
        )

        self.end_date_edit = QLineEdit()
        self.end_date_edit.setPlaceholderText(
            "YYYY-MM-DD (optional)"
        )

        # Description
        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText(
            "Describe the geological project..."
        )
        self.description_edit.setMinimumHeight(75)

        # Scientific objectives
        self.objectives_edit = QTextEdit()
        self.objectives_edit.setPlaceholderText(
            "Describe the scientific objectives and research questions..."
        )
        self.objectives_edit.setMinimumHeight(90)

        # Form fields
        form.addRow("Project code *", self.code_edit)
        form.addRow("Project name *", self.name_edit)
        form.addRow("Study area", self.study_area_edit)
        form.addRow("Principal investigator", self.investigator_edit)
        form.addRow("Institution", self.institution_edit)
        form.addRow("Project status", self.status_combo)
        form.addRow("Start date", self.start_date_edit)
        form.addRow("End date", self.end_date_edit)
        form.addRow("Description", self.description_edit)
        form.addRow("Scientific objectives", self.objectives_edit)

        layout.addLayout(form)

        note = QLabel(
            "* Required fields. Dates must use YYYY-MM-DD format."
        )
        note.setStyleSheet(
            "color: #526174; font-size: 11px; font-weight: normal;"
        )
        layout.addWidget(note)

        # Dialog buttons
        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel_button = QPushButton("Cancel")
        save_button = QPushButton("Save Project")
        save_button.setDefault(True)

        cancel_button.clicked.connect(self.reject)
        save_button.clicked.connect(self._save)

        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

    def _populate_fields(self):
        """Populate the dialog when editing an existing project."""

        project = self.project

        self.code_edit.setText(project.project_code or "")
        self.name_edit.setText(project.name or "")
        self.study_area_edit.setText(project.study_area or "")
        self.investigator_edit.setText(
            project.principal_investigator or ""
        )
        self.institution_edit.setText(project.institution or "")

        self.status_combo.setCurrentText(
            project.status or "Active"
        )

        self.start_date_edit.setText(
            project.start_date.isoformat()
            if project.start_date else ""
        )

        self.end_date_edit.setText(
            project.end_date.isoformat()
            if project.end_date else ""
        )

        self.description_edit.setPlainText(
            project.description or ""
        )

        self.objectives_edit.setPlainText(
            project.scientific_objectives or ""
        )

    @staticmethod
    def _parse_date(value, field_name):
        """Validate and convert an optional date."""

        value = value.strip()

        if not value:
            return None

        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValueError(
                f"{field_name} must be a valid date in YYYY-MM-DD format."
            )

    def _save(self):
        """Validate the form and prepare project data."""

        try:
            project_code = self.code_edit.text().strip()
            name = self.name_edit.text().strip()

            if not project_code:
                raise ValueError("Project code is required.")

            if not name:
                raise ValueError("Project name is required.")

            start_date = self._parse_date(
                self.start_date_edit.text(),
                "Start date",
            )

            end_date = self._parse_date(
                self.end_date_edit.text(),
                "End date",
            )

            if start_date and end_date and end_date < start_date:
                raise ValueError(
                    "End date cannot be earlier than start date."
                )

            self.project_data = {
                "project_code": project_code,
                "name": name,
                "study_area": (
                    self.study_area_edit.text().strip() or None
                ),
                "principal_investigator": (
                    self.investigator_edit.text().strip() or None
                ),
                "institution": (
                    self.institution_edit.text().strip() or None
                ),
                "status": self.status_combo.currentText(),
                "start_date": start_date,
                "end_date": end_date,
                "description": (
                    self.description_edit.toPlainText().strip() or None
                ),
                "scientific_objectives": (
                    self.objectives_edit.toPlainText().strip() or None
                ),
            }

            self.accept()

        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Project Information",
                str(error),
            )


# ============================================================
# GEOLOGICAL PROJECTS MANAGEMENT PAGE
# ============================================================

class ProjectsPage(QWidget):
    """Functional geological project management page."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("ProjectsPage")
        self.setStyleSheet("""
            QWidget#ProjectsPage {
                background-color: #F3F6FA;
                color: #243447;
            }
            QLabel {
                color: #243447;
                background-color: transparent;
            }
            QLineEdit, QTextEdit, QComboBox {
                background-color: #FFFFFF;
                color: #202B3C;
                border: 1px solid #B8C4D1;
                border-radius: 6px;
                padding: 7px 9px;
                selection-background-color: #2878C7;
                selection-color: #FFFFFF;
            }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
                border: 2px solid #2878C7;
            }
            QPushButton {
                background-color: #E8EEF5;
                color: #1E293B;
                border: 1px solid #C5D0DD;
                border-radius: 6px;
                padding: 8px 14px;
                font-weight: 600;
                min-height: 20px;
            }
            QPushButton#AddProjectButton {
                background-color: #DCEFE5;
                color: #14532D;
                border: 1px solid #A7D3B5;
            }
            QPushButton#AddProjectButton:hover {
                background-color: #C8E6D3;
            }
            QPushButton#DeleteProjectButton {
                background-color: #FCE8E8;
                color: #8F1D1D;
                border: 1px solid #E8B8B8;
            }
            QPushButton#DeleteProjectButton:hover {
                background-color: #F7D5D5;
            }
            QPushButton:hover {
                background-color: #D5E2F0;
                color: #102A43;
                border: 1px solid #8FAAC5;
            }
            QPushButton:pressed {
                background-color: #BFCFE0;
                color: #102A43;
            }
            QPushButton:disabled {
                background-color: #F1F3F5;
                color: #9CA3AF;
                border: 1px solid #E5E7EB;
            }
            QTableWidget {
                background-color: #FFFFFF;
                alternate-background-color: #F5F8FC;
                color: #243447;
                gridline-color: #DCE3EB;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                selection-background-color: #D8E9FA;
                selection-color: #172B45;
            }
            QTableWidget::item {
                padding: 6px;
                color: #243447;
            }
            QHeaderView::section {
                background-color: #DCE6F0;
                color: #172B45;
                padding: 9px 7px;
                border: none;
                border-right: 1px solid #C7D2DF;
                border-bottom: 1px solid #B8C4D1;
                font-weight: 700;
            }
            QTableCornerButton::section {
                background-color: #DCE6F0;
                border: none;
            }
        """)

        self._build_ui()
        self.refresh_projects()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)

        # Page heading
        title = QLabel("Geological Projects")
        title.setStyleSheet(
            "font-size: 23px; font-weight: bold; color: #23364D;"
        )

        subtitle = QLabel(
            "Register, search and manage geological research projects."
        )
        subtitle.setStyleSheet(
            "font-size: 12px; color: #667085;"
        )

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)

        # Search and toolbar
        toolbar = QHBoxLayout()

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Search by project code, name or study area..."
        )
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(
            self.refresh_projects
        )

        self.add_button = QPushButton("+ New Project")
        self.add_button.setObjectName("AddProjectButton")
        self.edit_button = QPushButton("Edit")
        self.edit_button.setObjectName("EditProjectButton")
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("DeleteProjectButton")
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("RefreshProjectsButton")

        self.add_button.clicked.connect(self.add_project)
        self.edit_button.clicked.connect(self.edit_project)
        self.delete_button.clicked.connect(self.delete_project)
        self.refresh_button.clicked.connect(self.refresh_projects)

        toolbar.addWidget(self.search_edit, 1)
        toolbar.addWidget(self.add_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.delete_button)
        toolbar.addWidget(self.refresh_button)

        main_layout.addLayout(toolbar)

        # Projects table
        self.table = QTableWidget()
        self.table.setColumnCount(8)

        self.table.setHorizontalHeaderLabels([
            "Project Code",
            "Project Name",
            "Study Area",
            "Principal Investigator",
            "Institution",
            "Status",
            "Start Date",
            "End Date",
        ])

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        header.setStretchLastSection(True)

        self.table.doubleClicked.connect(
            self.edit_project
        )

        main_layout.addWidget(self.table, 1)

        # Record count
        self.count_label = QLabel("Projects: 0")
        self.count_label.setStyleSheet(
            "color: #667085; font-size: 12px; padding: 4px;"
        )

        main_layout.addWidget(self.count_label)

    # --------------------------------------------------------
    # LOAD AND DISPLAY PROJECTS
    # --------------------------------------------------------

    def refresh_projects(self):
        """Reload projects from the database."""

        keyword = self.search_edit.text().strip()

        try:
            with get_session() as session:
                service = ProjectService(session)

                if keyword:
                    projects = service.search_projects(keyword)
                else:
                    projects = service.get_all_projects()

                # Extract values before closing the session.
                rows = [
                    {
                        "id": project.id,
                        "project_code": project.project_code,
                        "name": project.name,
                        "study_area": project.study_area,
                        "principal_investigator":
                            project.principal_investigator,
                        "institution": project.institution,
                        "status": project.status,
                        "start_date": project.start_date,
                        "end_date": project.end_date,
                    }
                    for project in projects
                ]

            self.table.setSortingEnabled(False)
            self.table.setRowCount(0)

            for project in rows:
                row = self.table.rowCount()
                self.table.insertRow(row)

                values = [
                    project["project_code"],
                    project["name"],
                    project["study_area"],
                    project["principal_investigator"],
                    project["institution"],
                    project["status"],
                    project["start_date"],
                    project["end_date"],
                ]

                for column, value in enumerate(values):

                    if isinstance(value, date):
                        display_value = value.isoformat()
                    else:
                        display_value = (
                            str(value) if value is not None else ""
                        )

                    item = QTableWidgetItem(display_value)

                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        project["id"],
                    )

                    if column in (0, 5):
                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignCenter
                        )

                    self.table.setItem(row, column, item)

            self.table.setSortingEnabled(True)

            self.count_label.setText(
                f"Projects: {len(rows)}"
                + (
                    f" (filtered by: {keyword})"
                    if keyword else ""
                )
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load projects:\n{error}",
            )

    # --------------------------------------------------------
    # SELECT PROJECT
    # --------------------------------------------------------

    def _selected_project_id(self):
        """Return the ID of the selected project."""

        row = self.table.currentRow()

        if row < 0:
            return None

        item = self.table.item(row, 0)

        if item is None:
            return None

        return item.data(
            Qt.ItemDataRole.UserRole
        )

    # --------------------------------------------------------
    # ADD PROJECT
    # --------------------------------------------------------

    def add_project(self):
        """Register a new geological project."""

        dialog = ProjectDialog(parent=self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            with get_session() as session:
                service = ProjectService(session)
                service.create_project(**dialog.project_data)

            QMessageBox.information(
                self,
                "Project Registered",
                "The geological project was successfully registered.",
            )

            self.refresh_projects()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Registration Error",
                f"Could not register the project:\n{error}",
            )

    # --------------------------------------------------------
    # EDIT PROJECT
    # --------------------------------------------------------

    def edit_project(self):
        """Edit the selected geological project."""

        project_id = self._selected_project_id()

        if project_id is None:
            QMessageBox.information(
                self,
                "Select a Project",
                "Please select a project to edit.",
            )
            return

        try:
            with get_session() as session:
                service = ProjectService(session)
                project = service.get_project(project_id)

                if project is None:
                    raise ValueError(
                        "The selected project no longer exists."
                    )

                dialog = ProjectDialog(project, self)

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            with get_session() as session:
                service = ProjectService(session)

                service.update_project(
                    project_id,
                    **dialog.project_data,
                )

            QMessageBox.information(
                self,
                "Project Updated",
                "The project information was successfully updated.",
            )

            self.refresh_projects()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Update Error",
                f"Could not update the project:\n{error}",
            )

    # --------------------------------------------------------
    # DELETE PROJECT
    # --------------------------------------------------------

    def delete_project(self):
        """Delete the selected project after confirmation."""

        project_id = self._selected_project_id()

        if project_id is None:
            QMessageBox.information(
                self,
                "Select a Project",
                "Please select a project to delete.",
            )
            return

        row = self.table.currentRow()
        project_code = self.table.item(row, 0).text()

        answer = QMessageBox.warning(
            self,
            "Confirm Project Deletion",
            f"Are you sure you want to delete project "
            f"'{project_code}'?\n\n"
            "WARNING: All samples associated with this project "
            "will also be deleted.\n\n"
            "This operation cannot be undone.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            with get_session() as session:
                service = ProjectService(session)
                service.delete_project(project_id)

            QMessageBox.information(
                self,
                "Project Deleted",
                "The project was successfully deleted.",
            )

            self.refresh_projects()

        except Exception as error:
            QMessageBox.critical(
                self,
                "Deletion Error",
                f"Could not delete the project:\n{error}",
            )

    # --------------------------------------------------------
    # MAIN WINDOW COMPATIBILITY
    # --------------------------------------------------------

    def refresh_data(self):
        """Allow the main window to refresh this page."""

        self.refresh_projects()
