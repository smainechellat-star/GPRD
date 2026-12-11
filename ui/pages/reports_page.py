"""GPRD - Report Generator page (multi-section support)."""
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QListWidget, QListWidgetItem, QGroupBox, QMessageBox, QTextEdit,
    QFormLayout, QLineEdit, QFileDialog, QScrollArea, QSplitter,
)

from database.session import SessionLocal
from database.models import Project, Sample, MeasuredSection, BibliographicReference
from services.report_service import ReportService


_GREEN_STYLE = (
    "QPushButton { background-color: #4CAF50; color: white; font-weight: bold; border-radius: 4px; padding: 6px; }"
    "QPushButton:hover { background-color: #43A047; }"
)


class ReportsPage(QWidget):
    def __init__(self, session=None):
        super().__init__()
        self.session = session or SessionLocal()
        self.service = ReportService(self.session)

        self.current_report_id = None
        self.current_report_path = None

        self.init_ui()
        self.refresh_data()

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(15, 15, 15, 15)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---------------- Left: scrollable config ----------------
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)

        # Report Type
        type_group = QGroupBox("Report Type")
        type_form = QFormLayout(type_group)
        self.report_type_combo = QComboBox()
        self.report_type_combo.addItem("Individual Sample Report", "individual_sample")
        self.report_type_combo.addItem("Comparative Sample Report", "comparative_samples")
        self.report_type_combo.addItem("Stratigraphic Section Report", "stratigraphic_section")
        self.report_type_combo.addItem("Correlation Report (2+ sections)", "correlation_sections")
        self.report_type_combo.addItem("Integrated Geological Report", "integrated_geological")
        type_form.addRow("Type:", self.report_type_combo)
        left_layout.addWidget(type_group)

        # Geological Project
        proj_group = QGroupBox("Geological Project")
        proj_form = QFormLayout(proj_group)
        self.project_combo = QComboBox()
        self.project_combo.currentIndexChanged.connect(self.on_project_changed)
        proj_form.addRow("Project:", self.project_combo)
        left_layout.addWidget(proj_group)

        # Samples / Sections
        samp_group = QGroupBox("Samples / Sections")
        samp_layout = QVBoxLayout(samp_group)
        
        samp_layout.addWidget(QLabel("Samples (multi-select for comparison)"))
        self.samples_list = QListWidget()
        self.samples_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.samples_list.setMinimumHeight(80)
        samp_layout.addWidget(self.samples_list)
        
        samp_layout.addWidget(QLabel("Measured sections (multi-select for correlation)"))
        self.sections_list = QListWidget()
        self.sections_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.sections_list.setMinimumHeight(80)
        samp_layout.addWidget(self.sections_list)
        
        left_layout.addWidget(samp_group)

        # Document Options (Language removed)
        opt_group = QGroupBox("Document Options")
        opt_form = QFormLayout(opt_group)
        self.author_edit = QLineEdit()
        self.institution_edit = QLineEdit("University Constantine 1")
        opt_form.addRow("Author:", self.author_edit)
        opt_form.addRow("Institution:", self.institution_edit)
        left_layout.addWidget(opt_group)

        # Additional References
        ref_group = QGroupBox("Additional References (from Reference Library)")
        ref_layout = QVBoxLayout(ref_group)
        ref_layout.addWidget(QLabel("Optional — attach library references"))
        self.refs_list = QListWidget()
        self.refs_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.refs_list.setMaximumHeight(100)
        ref_layout.addWidget(self.refs_list)
        left_layout.addWidget(ref_group)

        # Generate Button
        self.generate_button = QPushButton("Generate Report")
        self.generate_button.setMinimumHeight(40)
        self.generate_button.clicked.connect(self.on_generate)
        self._original_button_style = self.generate_button.styleSheet()
        left_layout.addWidget(self.generate_button)

        # Status Label
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #2E7D32; font-weight: bold; padding: 4px;")
        self.status_label.setWordWrap(True)
        left_layout.addWidget(self.status_label)

        # Export Button
        self.export_button = QPushButton("Export Report as DOCX")
        self.export_button.setMinimumHeight(36)
        self.export_button.clicked.connect(self.on_export)
        self.export_button.setEnabled(False)
        left_layout.addWidget(self.export_button)

        left_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(left)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        # ---------------- Right: log ----------------
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.addWidget(QLabel("Validation & Report Log"))
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        right_layout.addWidget(self.log_view)

        splitter.addWidget(scroll)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([620, 620])
        outer.addWidget(splitter)

    def refresh_data(self):
        try:
            projects = self.session.query(Project).order_by(Project.name).all()
            self.project_combo.blockSignals(True)
            self.project_combo.clear()
            for p in projects:
                self.project_combo.addItem(f"{p.project_code} — {p.name}", p.id)
            self.project_combo.blockSignals(False)

            self.refs_list.clear()
            refs = self.session.query(BibliographicReference).filter(BibliographicReference.is_active == True).order_by(BibliographicReference.title).all()
            for ref in refs:
                item = QListWidgetItem(f"{ref.authors or 'Unknown'} ({ref.year or 'n.d.'}) — {ref.title[:70]}")
                item.setData(Qt.ItemDataRole.UserRole, ref.id)
                self.refs_list.addItem(item)

            if self.project_combo.count() == 0:
                self._log("No projects found.")
            else:
                self.on_project_changed()
        except Exception as exc:
            self._log(f"Refresh error: {exc}")

    def on_project_changed(self):
        pid = self.project_combo.currentData()
        self.samples_list.clear()
        self.sections_list.clear()
        if not pid: return
        
        for s in self.session.query(Sample).filter(Sample.project_id == pid).order_by(Sample.sample_code).all():
            item = QListWidgetItem(f"{s.sample_code} — {s.lithology or ''} {s.formation or ''}")
            item.setData(Qt.ItemDataRole.UserRole, s.id)
            self.samples_list.addItem(item)
            
        for sec in self.session.query(MeasuredSection).filter(MeasuredSection.project_id == pid).all():
            item = QListWidgetItem(f"{sec.section_code} — {sec.name}")
            item.setData(Qt.ItemDataRole.UserRole, sec.id)
            self.sections_list.addItem(item)

    def on_generate(self):
        self._reset_generate_button()
        self.current_report_id = None
        self.current_report_path = None
        self.export_button.setEnabled(False)

        rtype = self.report_type_combo.currentData()
        
        # Language is removed; it will default to 'en' in the backend
        options = {
            "author": self.author_edit.text().strip(),
            "institution": self.institution_edit.text().strip() or "GPRD",
        }
        manual_refs = [i.data(Qt.ItemDataRole.UserRole) for i in self.refs_list.selectedItems()]

        try:
            if rtype == "individual_sample":
                items = self.samples_list.selectedItems()
                if not items: return self._log("Select one sample.")
                self._handle_result(self.service.generate_individual_report(items[0].data(Qt.ItemDataRole.UserRole), options, manual_refs))
            
            elif rtype == "comparative_samples":
                items = self.samples_list.selectedItems()
                if len(items) < 2: return self._log("Select at least two samples.")
                self._handle_result(self.service.generate_comparative_report([i.data(Qt.ItemDataRole.UserRole) for i in items], options, manual_refs))
            
            elif rtype == "stratigraphic_section":
                items = self.sections_list.selectedItems()
                if not items: return self._log("Select a measured section.")
                self._handle_result(self.service.generate_stratigraphic_report(items[0].data(Qt.ItemDataRole.UserRole), options, manual_refs))
            
            elif rtype == "correlation_sections":
                items = self.sections_list.selectedItems()
                if len(items) < 2: return self._log("Select at least two measured sections for correlation.")
                self._handle_result(self.service.generate_correlation_report([i.data(Qt.ItemDataRole.UserRole) for i in items], options, manual_refs))
            
            elif rtype == "integrated_geological":
                pid = self.project_combo.currentData()
                if not pid: return self._log("Select a project.")
                items = self.sections_list.selectedItems()
                sec_id = items[0].data(Qt.ItemDataRole.UserRole) if items else None
                self._handle_result(self.service.generate_integrated_report(pid, sec_id, options, manual_refs))
                
        except Exception as exc:
            self._log(f"Generation error: {exc}")
            self.status_label.setText(f"✗ {exc}")
            self.status_label.setStyleSheet("color: #C62828; font-weight: bold; padding: 4px;")

    def _handle_result(self, result: dict):
        if not result.get("success"):
            self._log("Validation issues:")
            for issue in result.get("validation", {}).get("issues", []): self._log(f"  - {issue}")
            for w in result.get("validation", {}).get("warnings", []): self._log(f"  Warning: {w}")
            self.status_label.setText("✗ Report not generated — see log.")
            self.status_label.setStyleSheet("color: #C62828; font-weight: bold; padding: 4px;")
            return

        self.current_report_id = result.get("report_id")
        self.current_report_path = result.get("file_path")
        self.generate_button.setStyleSheet(_GREEN_STYLE)
        self.generate_button.setText("✓ Report Generated")
        self.status_label.setText(f"Report generated:\n{self.current_report_path}")
        self.status_label.setStyleSheet("color: #2E7D32; font-weight: bold; padding: 4px;")
        self.export_button.setEnabled(True)
        self._log(f"Report generated: {self.current_report_path}")
        for w in result.get("validation", {}).get("warnings", []): self._log(f"  Warning: {w}")

    def _reset_generate_button(self):
        self.generate_button.setStyleSheet(self._original_button_style)
        self.generate_button.setText("Generate Report")
        self.status_label.setText("")
        self.status_label.setStyleSheet("color: #2E7D32; font-weight: bold; padding: 4px;")

    def on_export(self):
        if not self.current_report_path: return
        suggested = str(Path(self.current_report_path).with_suffix(""))
        base_path, _ = QFileDialog.getSaveFileName(self, "Export Report as DOCX", suggested, "Word Document (*.docx)")
        if not base_path: return
        
        docx_dest = Path(base_path).with_suffix(".docx")
        self.export_button.setEnabled(False)
        self.export_button.setText("Exporting…")
        try:
            shutil.copy2(self.current_report_path, docx_dest)
            QMessageBox.information(self, "Export Successful", f"Report saved to:\n{docx_dest}")
            self._log(f"Exported DOCX → {docx_dest}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))
            self._log(f"Export failed: {exc}")
        finally:
            self.export_button.setEnabled(True)
            self.export_button.setText("Export Report as DOCX")

    def _log(self, text: str):
        self.log_view.append(text)