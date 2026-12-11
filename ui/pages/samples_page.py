"""GPRD Geological Samples management page."""
from datetime import date
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QDialog, QFormLayout, QDialogButtonBox, QTextEdit, QAbstractItemView,
)

from database.session import get_session
from services.project_service import ProjectService
from services.sample_service import SampleService


ROCK_TYPES = [
    "Clastic (sandstone, conglomerate, siltstone, shale)",
    "Chemical (gypsum, anhydrite, travertine, chemical chert)",
    "Biogenic / Organic (coal, chalk, coquina, reef limestone)",
    "Chemically/Biochemically (oolitic, stromatolitic, thrombolitic limestone)",
    "Mixed Clastic-Biogenic (sandy limestone, bioclastic sandstone, fossiliferous shale)",
    "Mixed Clastic-Chemical (gypsiferous sandstone, dolomitic sandstone, calcareous conglomerate)",
    "Mixed Biogenic-Chemical (oobioclastic limestone, dolomitic fossiliferous limestone)",
    "Mixed Clastic-Biogenic-Chemical (sandy bioclastic limestone, fossiliferous calcareous sandstone)"
]
SAMPLE_STATUSES = ["Registered", "Prepared", "Analyzed", "Validated", "Archived"]


def _text(value):
    if value is None:
        return ""
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


class SampleDialog(QDialog):
    """Create/edit form. Coordinates and dates are validated before saving."""

    def __init__(self, projects, sample_data=None, parent=None):
        super().__init__(parent)
        self.sample_data = sample_data or {}
        self.setWindowTitle("Edit Geological Sample" if sample_data else "New Geological Sample")
        self.setMinimumWidth(540)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.project_combo = QComboBox()
        for project in projects:
            self.project_combo.addItem(
                f"{project['project_code']} — {project['name']}", project["id"]
            )

        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("e.g. SED-001")
        self.locality_edit = QLineEdit()
        self.latitude_edit = QLineEdit()
        self.latitude_edit.setPlaceholderText("Decimal degrees")
        self.longitude_edit = QLineEdit()
        self.longitude_edit.setPlaceholderText("Decimal degrees")
        self.elevation_edit = QLineEdit()
        self.elevation_edit.setPlaceholderText("Metres")
        self.formation_edit = QLineEdit()
        self.age_edit = QLineEdit()
        self.lithology_edit = QLineEdit()
        self.rock_type_combo = QComboBox()
        self.rock_type_combo.addItems(ROCK_TYPES)
        self.date_edit = QLineEdit()
        self.date_edit.setPlaceholderText("YYYY-MM-DD (optional)")
        self.collector_edit = QLineEdit()
        self.status_combo = QComboBox()
        self.status_combo.addItems(SAMPLE_STATUSES)
        self.notes_edit = QTextEdit()
        self.notes_edit.setMinimumHeight(85)

        fields = [
            ("Geological project *", self.project_combo),
            ("Sample code *", self.code_edit),
            ("Locality", self.locality_edit),
            ("Latitude", self.latitude_edit),
            ("Longitude", self.longitude_edit),
            ("Elevation (m)", self.elevation_edit),
            ("Formation", self.formation_edit),
            ("Geological age", self.age_edit),
            ("Lithology", self.lithology_edit),
            ("Rock type", self.rock_type_combo),
            ("Collection date", self.date_edit),
            ("Collector", self.collector_edit),
            ("Status", self.status_combo),
            ("Field notes", self.notes_edit),
        ]
        for label, widget in fields:
            form.addRow(label, widget)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._load_values()
        self.setStyleSheet("""
            QDialog { background: #F3F6FA; color: #243447; }
            QLabel { color: #243447; }
            QLineEdit, QComboBox, QTextEdit {
                background: white; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 6px;
            }
            QPushButton {
                background: #E5ECF3; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 7px 14px;
            }
        """)

    def _load_values(self):
        d = self.sample_data
        if not d:
            return
        index = self.project_combo.findData(d.get("project_id"))
        if index >= 0:
            self.project_combo.setCurrentIndex(index)
        mapping = [
            (self.code_edit, "sample_code"),
            (self.locality_edit, "locality"),
            (self.latitude_edit, "latitude"),
            (self.longitude_edit, "longitude"),
            (self.elevation_edit, "elevation_m"),
            (self.formation_edit, "formation"),
            (self.age_edit, "geological_age"),
            (self.lithology_edit, "lithology"),
            (self.date_edit, "collection_date"),
            (self.collector_edit, "collector"),
        ]
        for widget, key in mapping:
            widget.setText(_text(d.get(key)))
        for combo, key, default in [
            (self.rock_type_combo, "rock_type", "Undetermined"),
            (self.status_combo, "status", "Registered"),
        ]:
            index = combo.findText(d.get(key) or default)
            if index >= 0:
                combo.setCurrentIndex(index)
        self.notes_edit.setPlainText(d.get("field_notes") or "")

    @staticmethod
    def _float_or_none(raw, label):
        raw = raw.strip()
        if not raw:
            return None
        try:
            result = float(raw.replace(",", "."))
        except ValueError:
            raise ValueError(f"{label} must be a valid number.")
        if not math.isfinite(result):
            raise ValueError(f"{label} must be finite.")
        return result

    def _validate(self):
        if self.project_combo.currentData() is None:
            QMessageBox.warning(self, "Missing project", "Select a geological project.")
            return
        code = self.code_edit.text().strip()
        if not code:
            QMessageBox.warning(self, "Missing sample code", "Sample code is required.")
            self.code_edit.setFocus()
            return
        try:
            lat = self._float_or_none(self.latitude_edit.text(), "Latitude")
            lon = self._float_or_none(self.longitude_edit.text(), "Longitude")
            elev = self._float_or_none(self.elevation_edit.text(), "Elevation")
            if (lat is None) != (lon is None):
                raise ValueError("Enter both latitude and longitude, or leave both blank.")
            if lat is not None and not -90 <= lat <= 90:
                raise ValueError("Latitude must be between -90 and 90.")
            if lon is not None and not -180 <= lon <= 180:
                raise ValueError("Longitude must be between -180 and 180.")
            date_text = self.date_edit.text().strip()
            collection_date = date.fromisoformat(date_text) if date_text else None
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid sample information", str(exc))
            return

        self.sample_data = {
            "project_id": self.project_combo.currentData(),
            "sample_code": code,
            "locality": self.locality_edit.text().strip() or None,
            "latitude": lat,
            "longitude": lon,
            "elevation_m": elev,
            "formation": self.formation_edit.text().strip() or None,
            "geological_age": self.age_edit.text().strip() or None,
            "lithology": self.lithology_edit.text().strip() or None,
            "rock_type": self.rock_type_combo.currentText(),
            "collection_date": collection_date,
            "collector": self.collector_edit.text().strip() or None,
            "status": self.status_combo.currentText(),
            "field_notes": self.notes_edit.toPlainText().strip() or None,
        }
        self.accept()


class SamplesPage(QWidget):
    """Sample registration, editing, deletion, search and project filtering."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project_labels = {}
        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 22)
        root.setSpacing(12)

        title = QLabel("Geological Samples")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Register and manage field samples and their geological context."
        )
        subtitle.setObjectName("pageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        bar = QHBoxLayout()
        self.add_button = QPushButton("+ New Sample")
        self.add_button.setObjectName("addButton")
        self.edit_button = QPushButton("Edit")
        self.delete_button = QPushButton("Delete")
        self.refresh_button = QPushButton("Refresh")
        self.project_filter = QComboBox()
        self.project_filter.setMinimumWidth(210)
        self.project_filter.addItem("All projects", None)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search code, locality, formation, lithology...")
        self.search_edit.setClearButtonEnabled(True)
        bar.addWidget(self.add_button)
        bar.addWidget(self.edit_button)
        bar.addWidget(self.delete_button)
        bar.addWidget(self.refresh_button)
        bar.addSpacing(8)
        bar.addWidget(QLabel("Project:"))
        bar.addWidget(self.project_filter)
        bar.addWidget(self.search_edit, 1)
        root.addLayout(bar)

        self.info_label = QLabel("0 samples")
        self.info_label.setObjectName("pageSubtitle")
        root.addWidget(self.info_label)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Sample Code", "Project", "Locality", "Formation", "Geological Age",
            "Lithology", "Rock Type", "Collection Date", "Status"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

        self.add_button.clicked.connect(self.add_sample)
        self.edit_button.clicked.connect(self.edit_sample)
        self.delete_button.clicked.connect(self.delete_sample)
        self.refresh_button.clicked.connect(self.refresh_data)
        self.project_filter.currentIndexChanged.connect(self.refresh_data)
        self.search_edit.textChanged.connect(self.refresh_data)
        self.table.doubleClicked.connect(self.edit_sample)

        self.setStyleSheet("""
            QWidget { color: #243447; }
            QLabel#pageTitle { color: #1D3557; font-size: 22px; font-weight: 700; }
            QLabel#pageSubtitle { color: #536579; }
            QLineEdit, QComboBox {
                background: #FFFFFF; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 7px;
            }
            QTableWidget {
                background: #FFFFFF; alternate-background-color: #F3F6FA;
                color: #243447; gridline-color: #D8E0E8; border: 1px solid #CFD8E3;
                selection-background-color: #D6E8FA; selection-color: #17324D;
            }
            QHeaderView::section {
                background: #E7EDF4; color: #243447; padding: 8px;
                border: 0; border-bottom: 1px solid #C7D2DE; font-weight: 600;
            }
            QPushButton {
                background: #E5ECF3; color: #243447; border: 1px solid #B8C5D3;
                border-radius: 5px; padding: 8px 12px; font-weight: 600;
            }
            QPushButton:hover { background: #D6E4F0; }
            QPushButton#addButton {
                background: #287A4B; color: white; border: 1px solid #236B42;
            }
            QPushButton#addButton:hover { background: #21683F; }
        """)

    def _get_projects(self):
        with get_session() as session:
            projects = ProjectService(session).get_all_projects()
            return [
                {"id": p.id, "project_code": p.project_code, "name": p.name}
                for p in projects
            ]

    def refresh_data(self, *_args):
        try:
            selected_project = self.project_filter.currentData()
            keyword = self.search_edit.text().strip()
            projects = self._get_projects()
            self.project_labels = {
                p["id"]: f'{p["project_code"]} — {p["name"]}' for p in projects
            }

            self.project_filter.blockSignals(True)
            self.project_filter.clear()
            self.project_filter.addItem("All projects", None)
            for p in projects:
                self.project_filter.addItem(
                    f'{p["project_code"]} — {p["name"]}', p["id"]
                )
            index = self.project_filter.findData(selected_project)
            if index >= 0:
                self.project_filter.setCurrentIndex(index)
            self.project_filter.blockSignals(False)

            with get_session() as session:
                service = SampleService(session)
                if keyword:
                    samples = service.search_samples(keyword)
                elif selected_project is not None:
                    samples = service.get_samples_by_project(selected_project)
                else:
                    samples = service.get_all_samples()

                rows = []
                for sample in samples:
                    if selected_project is not None and sample.project_id != selected_project:
                        continue
                    rows.append({
                        "id": sample.id,
                        "project_id": sample.project_id,
                        "values": [
                            sample.sample_code or "",
                            self.project_labels.get(sample.project_id, "Unknown project"),
                            sample.locality or "",
                            sample.formation or "",
                            sample.geological_age or "",
                            sample.lithology or "",
                            sample.rock_type or "",
                            _text(sample.collection_date),
                            sample.status or "",
                        ],
                    })
            self._populate_table(rows)
            self.info_label.setText(f"{len(rows)} geological sample(s)")
            self.add_button.setEnabled(bool(projects))
            self.add_button.setToolTip(
                "" if projects else "Create a geological project before registering samples."
            )
        except Exception as exc:
            self.project_filter.blockSignals(False)
            QMessageBox.critical(self, "Samples", f"Could not load geological samples:\n{exc}")

    def _populate_table(self, rows):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        for record in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, value in enumerate(record["values"]):
                cell = QTableWidgetItem(str(value))
                cell.setData(Qt.ItemDataRole.UserRole, record["id"])
                self.table.setItem(row, column, cell)
        self.table.setSortingEnabled(True)

    def _selected_id(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return None
        cell = self.table.item(selected[0].row(), 0)
        return cell.data(Qt.ItemDataRole.UserRole) if cell else None

    def add_sample(self):
        try:
            projects = self._get_projects()
            if not projects:
                QMessageBox.information(
                    self, "No projects",
                    "Create a geological project before registering a sample."
                )
                return
            dialog = SampleDialog(projects, parent=self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            with get_session() as session:
                SampleService(session).create_sample(**dialog.sample_data)
            self.refresh_data()
            QMessageBox.information(self, "Saved", "The geological sample was saved.")
        except Exception as exc:
            QMessageBox.critical(self, "Could not save sample", str(exc))

    def edit_sample(self):
        sample_id = self._selected_id()
        if sample_id is None:
            QMessageBox.information(self, "Select a sample", "Select a sample to edit.")
            return
        try:
            with get_session() as session:
                sample = SampleService(session).get_sample(sample_id)
                data = {
                    key: getattr(sample, key)
                    for key in (
                        "project_id", "sample_code", "locality", "latitude",
                        "longitude", "elevation_m", "formation", "geological_age",
                        "lithology", "rock_type", "collection_date", "collector",
                        "status", "field_notes",
                    )
                }
            dialog = SampleDialog(self._get_projects(), sample_data=data, parent=self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            with get_session() as session:
                SampleService(session).update_sample(sample_id, **dialog.sample_data)
            self.refresh_data()
            QMessageBox.information(self, "Updated", "The geological sample was updated.")
        except Exception as exc:
            QMessageBox.critical(self, "Could not update sample", str(exc))

    def delete_sample(self):
        sample_id = self._selected_id()
        if sample_id is None:
            QMessageBox.information(self, "Select a sample", "Select a sample to delete.")
            return
        answer = QMessageBox.question(
            self, "Confirm deletion",
            "Delete the selected geological sample? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            with get_session() as session:
                SampleService(session).delete_sample(sample_id)
            self.refresh_data()
            QMessageBox.information(self, "Deleted", "The geological sample was deleted.")
        except Exception as exc:
            QMessageBox.critical(self, "Could not delete sample", str(exc))
