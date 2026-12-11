"""GUI for creating and managing Petrographic Analyses."""
from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QComboBox, QTextEdit, QDialogButtonBox, QFormLayout, QMessageBox,
    QRadioButton, QButtonGroup, QFileDialog, QGroupBox
)

from database.session import SessionLocal
from database.models import Sample, PetrographicImageSet
from repositories.analysis_repository import AnalysisRepository
from services.image_set_service import ImageSetService
from ui.pages.analysis_detail_page import AnalysisDetailWindow


class NewAnalysisDialog(QDialog):
    """Dialog to create a new Analysis, either using an existing Image Set or importing new ones."""
    
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("New Petrographic Analysis")
        self.setMinimumWidth(520)
        self.result_data = None
        
        self.xpl_files = []
        self.ppl_files = []

        layout = QVBoxLayout(self)

        # --- Sample Selection ---
        form = QFormLayout()
        self.sample_combo = QComboBox()
        self.sample_combo.addItem("(Independent analysis — no sample)", None)
        samples = self.session.query(Sample).order_by(Sample.sample_code).all()
        for s in samples:
            self.sample_combo.addItem(f"{s.sample_code} (Project ID: {s.project_id})", s.id)
        form.addRow("Select Sample:", self.sample_combo)
        layout.addLayout(form)

        # --- Image Source Group ---
        img_group = QGroupBox("Image Source")
        img_layout = QVBoxLayout(img_group)
        
        self.radio_existing = QRadioButton("Use existing Image Set")
        self.radio_import = QRadioButton("Import new image(s)")
        self.radio_existing.setChecked(True)
        
        group_btn = QButtonGroup(self)
        group_btn.addButton(self.radio_existing)
        group_btn.addButton(self.radio_import)
        
        # -- Existing Image Set Option --
        img_layout.addWidget(self.radio_existing)
        self.imgset_combo = QComboBox()
        self.imgset_combo.addItem("Select an Image Set...", None)
        image_sets = self.session.query(PetrographicImageSet).order_by(PetrographicImageSet.id.desc()).all()
        for i in image_sets:
            self.imgset_combo.addItem(f"{i.image_set_code} ({len(i.images)} images)", i.id)
        combo_layout = QHBoxLayout()
        combo_layout.addSpacing(20)
        combo_layout.addWidget(self.imgset_combo)
        img_layout.addLayout(combo_layout)
        
        # -- Import New Images Option --
        img_layout.addWidget(self.radio_import)
        import_widget = QWidget()
        import_layout = QVBoxLayout(import_widget)
        import_layout.setContentsMargins(20, 0, 0, 0)
        
        xpl_row = QHBoxLayout()
        self.btn_xpl = QPushButton("Select XPL image(s)…")
        self.lbl_xpl = QLabel("No XPL selected")
        self.lbl_xpl.setStyleSheet("color: #777;")
        self.btn_xpl.clicked.connect(self._select_xpl)
        xpl_row.addWidget(self.btn_xpl)
        xpl_row.addWidget(self.lbl_xpl, 1)
        
        ppl_row = QHBoxLayout()
        self.btn_ppl = QPushButton("Select PPL image(s)…")
        self.lbl_ppl = QLabel("No PPL selected")
        self.lbl_ppl.setStyleSheet("color: #777;")
        self.btn_ppl.clicked.connect(self._select_ppl)
        ppl_row.addWidget(self.btn_ppl)
        ppl_row.addWidget(self.lbl_ppl, 1)
        
        import_layout.addLayout(xpl_row)
        import_layout.addLayout(ppl_row)
        img_layout.addWidget(import_widget)
        
        self.radio_existing.toggled.connect(self._toggle_mode)
        self._toggle_mode()
        layout.addWidget(img_group)

        # --- Notes ---
        layout.addWidget(QLabel("Initial Notes:"))
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Optional initial observations...")
        self.notes_edit.setMaximumHeight(80)
        layout.addWidget(self.notes_edit)

        # --- Buttons ---
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _toggle_mode(self):
        is_existing = self.radio_existing.isChecked()
        self.imgset_combo.setEnabled(is_existing)
        self.btn_xpl.setEnabled(not is_existing)
        self.btn_ppl.setEnabled(not is_existing)

    def _select_xpl(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select XPL Images", "", "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)")
        if files:
            self.xpl_files = files
            self.lbl_xpl.setText(f"{len(files)} XPL image(s) selected")
            self.lbl_xpl.setStyleSheet("color: #2e7d32; font-weight: bold;")

    def _select_ppl(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select PPL Images", "", "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)")
        if files:
            self.ppl_files = files
            self.lbl_ppl.setText(f"{len(files)} PPL image(s) selected")
            self.lbl_ppl.setStyleSheet("color: #2e7d32; font-weight: bold;")

    def _on_accept(self):
        sample_id = self.sample_combo.currentData()
        notes = self.notes_edit.toPlainText().strip() or None
        is_existing = self.radio_existing.isChecked()
        
        if is_existing:
            imgset_id = self.imgset_combo.currentData()
            if imgset_id is None:
                QMessageBox.warning(self, "Missing Data", "You must select an existing Image Set.")
                return
            
            self.result_data = {"sample_id": sample_id, "image_set_id": imgset_id, "notes": notes}
            self.accept()
        else:
            if not self.xpl_files:
                QMessageBox.warning(self, "Missing Data", "You must select at least one XPL image.")
                return
            try:
                svc = ImageSetService(self.session)
                new_set = svc.create_image_set_with_xpl(self.xpl_files[0], sample_id=sample_id, source_type="Laboratory", description="Imported via Analysis")
                for extra_xpl in self.xpl_files[1:]: 
                    svc.add_xpl_image(new_set.id, extra_xpl)
                for ppl_file in self.ppl_files: 
                    svc.add_ppl_image(new_set.id, ppl_file)
                
                self.result_data = {"sample_id": sample_id, "image_set_id": new_set.id, "notes": notes}
                self.accept()
            except Exception as exc:
                self.session.rollback()
                QMessageBox.critical(self, "Error creating Image Set", str(exc))


class PetrographicAnalysisPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        
        title = QLabel("Petrographic Analyses")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Create and manage the interpretation workspace for your samples.")
        subtitle.setObjectName("PageDescription")
        root.addWidget(title)
        root.addWidget(subtitle)

        toolbar = QHBoxLayout()
        self.btn_new = QPushButton("New Analysis")
        self.btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new.setMinimumHeight(30)
        self.btn_new.clicked.connect(self._on_new_clicked)
        
        self.btn_open = QPushButton("Open Selected Analysis")
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.setMinimumHeight(30)
        self.btn_open.clicked.connect(self._on_open_clicked)

        self.btn_delete = QPushButton("Delete Selected")
        self.btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete.setMinimumHeight(30)
        self.btn_delete.clicked.connect(self._on_delete_clicked)

        toolbar.addWidget(self.btn_new)
        toolbar.addWidget(self.btn_open)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_delete)
        root.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Analysis Code", "Status", "Sample ID", "Image Set ID", "Created At"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._on_open_clicked)
        root.addWidget(self.table, 1)

    def refresh_data(self):
        with SessionLocal() as session:
            repo = AnalysisRepository(session)
            analyses = repo.get_all()
            
            self.table.setRowCount(len(analyses))
            for row, a in enumerate(analyses):
                self.table.setItem(row, 0, QTableWidgetItem(a.analysis_code))
                self.table.setItem(row, 1, QTableWidgetItem(a.status))
                sample_text = str(a.sample_id) if a.sample_id else "Independent"
                self.table.setItem(row, 2, QTableWidgetItem(sample_text))
                self.table.setItem(row, 3, QTableWidgetItem(str(a.image_set_id)))
                created = a.created_at.strftime("%Y-%m-%d %H:%M") if a.created_at else ""
                self.table.setItem(row, 4, QTableWidgetItem(created))
                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, a.id)

    def _on_new_clicked(self):
        with SessionLocal() as session:
            dlg = NewAnalysisDialog(session, self)
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_data:
                repo = AnalysisRepository(session)
                try:
                    analysis = repo.create(**dlg.result_data)
                    QMessageBox.information(self, "Created", f"Analysis {analysis.analysis_code} created successfully.")
                    self.refresh_data()
                except Exception as exc:
                    session.rollback()
                    QMessageBox.critical(self, "Error", str(exc))

    def _on_open_clicked(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "No selection", "Please select an analysis to open.")
            return
        
        analysis_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        dlg = AnalysisDetailWindow(analysis_id, self)
        dlg.exec()

    def _on_delete_clicked(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "No selection", "Select an analysis to delete.")
            return
            
        item = self.table.row(row) if hasattr(self.table, 'row') else self.table.item(row, 0)
        # Qt's table.item(row, 0) is correct
        item = self.table.item(row, 0)
        analysis_id = item.data(Qt.ItemDataRole.UserRole)
        code = item.text()

        reply = QMessageBox.question(self, "Confirm Delete", f"Delete analysis {code}?\nThis will remove all attached data.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            with SessionLocal() as session:
                repo = AnalysisRepository(session)
                repo.delete(analysis_id)
                self.refresh_data()