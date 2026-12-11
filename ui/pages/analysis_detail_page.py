"""Workspace for entering petrographic data for a specific analysis."""
import cv2
import numpy as np
import re
import urllib.parse
import os
import webbrowser
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QMouseEvent
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QComboBox, QDialogButtonBox, QFormLayout, QMessageBox,
    QGroupBox, QLineEdit, QDoubleSpinBox, QTabWidget, QListWidget, QListWidgetItem,
    QApplication, QFileDialog, QPlainTextEdit, QTextEdit,
    QSplitter, QScrollArea,
)
from bs4 import BeautifulSoup

from database.session import SessionLocal
from database.models import PetrographicAnalysis, PetrographicImage, BibliographicReference, ReferenceImage
from repositories.petrographic_data_repository import PetrographicDataRepository
from services.reference_service import ReferenceService
from services.classification_service import ClassificationService


# =========================================================
# Geological Glossary
# =========================================================
COMPONENT_GLOSSARY = {
    "Quartz": r"\bquartz\b", "Calcite": r"\bcalcite\b", "Dolomite": r"\bdolomite\b",
    "Feldspar": r"\bfeldspar\b", "Lithic Fragments": r"\blithic\b|\blithics\b",
    "Micas": r"\bmicas\b|\bmica\b|\bchlorite\b", "Ooids": r"\booid[s]?\b|\boolitic\b",
    "Peloids": r"\bpeloid[s]?\b|\bpellets?\b", "Intraclasts": r"\bintraclast[s]?\b",
    "Bioclasts/Fossils": r"\bbioclast[s]?\b|\bfossils?\b|\bshell[s]?\b|\bforaminifera\b",
    "Micrite": r"\bmicrite\b|\blime mud\b", "Sparite": r"\bsparite\b|\bsparry\b|\bspar\b",
    "Glauconite": r"\bglauconite\b", "Gypsum": r"\bgypsum\b", "Anhydrite": r"\banhydrite\b",
}

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}


# =========================================================
# Custom Image Canvas
# =========================================================
class InteractiveImageCanvas(QLabel):
    line_drawn = Signal(float)

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: #2b2b2b; color: white;")
        self.setMinimumSize(600, 400)
        self.measuring_mode = False
        self.start_point = None
        self.end_point = None

    def set_image(self, pixmap: QPixmap):
        scaled = pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.setPixmap(scaled)

    def set_measuring_mode(self, enabled: bool):
        self.measuring_mode = enabled
        if enabled:
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.unsetCursor(); self.start_point = None; self.end_point = None; self.update()

    def mousePressEvent(self, event: QMouseEvent):
        if self.measuring_mode and event.button() == Qt.MouseButton.LeftButton:
            self.start_point = event.position().toPoint()
            self.end_point = self.start_point
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.measuring_mode and self.start_point:
            self.end_point = event.position().toPoint(); self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self.measuring_mode and self.start_point and event.button() == Qt.MouseButton.LeftButton:
            self.end_point = event.position().toPoint()
            dx = self.end_point.x() - self.start_point.x()
            dy = self.end_point.y() - self.start_point.y()
            self.line_drawn.emit((dx ** 2 + dy ** 2) ** 0.5)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.start_point and self.end_point:
            painter = QPainter(self)
            painter.setPen(QPen(QColor(255, 50, 50), 2, Qt.PenStyle.SolidLine))
            painter.drawLine(self.start_point, self.end_point)


# =========================================================
# Dialogs
# =========================================================
class EditComponentDialog(QDialog):
    def __init__(self, name, category, percentage, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Component"); self.setMinimumWidth(350)
        layout = QVBoxLayout(self); form = QFormLayout()
        self.name_edit = QLineEdit(name); form.addRow("Name:", self.name_edit)
        self.cat_combo = QComboBox()
        self.cat_combo.addItems(["Framework", "Matrix", "Cement", "Pore", "Fossil", "Accessory"])
        self.cat_combo.setCurrentText(category); form.addRow("Category:", self.cat_combo)
        self.pct_spin = QDoubleSpinBox(); self.pct_spin.setRange(0.0, 100.0); self.pct_spin.setSuffix(" %")
        if percentage is not None:
            self.pct_spin.setValue(percentage)
        else:
            self.pct_spin.setValue(0.0); self.pct_spin.setSpecialValueText("Unmeasured")
        form.addRow("Percentage:", self.pct_spin); layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        val = self.pct_spin.value()
        return (self.name_edit.text().strip(), self.cat_combo.currentText(), val if val > 0 else None)


class AutoComponentRecognitionDialog(QDialog):
    def __init__(self, session, current_image_path, parent=None):
        super().__init__(parent)
        self.session = session
        self.current_image_path = current_image_path
        self.ref_service = ReferenceService(session)
        self.setWindowTitle("Auto Component Recognition")
        self.resize(750, 600)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget(); layout.addWidget(self.tabs)

        self.tab_library = QWidget(); lib_layout = QVBoxLayout(self.tab_library)
        form_lib = QFormLayout(); self.combo_books = QComboBox()
        self.combo_books.addItem("All Active References", None)
        for r in self.session.query(BibliographicReference).filter_by(is_active=True).all():
            self.combo_books.addItem(f"{r.ref_code}: {r.title[:50]}", r.id)
        form_lib.addRow("Select Book:", self.combo_books)
        self.query_lib = QLineEdit(); self.query_lib.setPlaceholderText("Enter keyword (e.g., oolitic grainstone)")
        form_lib.addRow("Keyword:", self.query_lib); lib_layout.addLayout(form_lib)
        btn_search_lib = QPushButton("Search Selected Book"); btn_search_lib.clicked.connect(self._do_search_library)
        lib_layout.addWidget(btn_search_lib); self.tabs.addTab(self.tab_library, "My Library (Text)")

        self.tab_web = QWidget(); web_layout = QVBoxLayout(self.tab_web)
        web_layout.addWidget(QLabel("Opens Google in your own browser. Copy the text you want, paste it below, then extract components."))
        form_web = QFormLayout(); self.query_web = QLineEdit(); self.query_web.setPlaceholderText("e.g., Oolitic limestone")
        form_web.addRow("Search Term:", self.query_web); web_layout.addLayout(form_web)
        self.btn_search_web = QPushButton("Open Google Search")
        self.btn_search_web.setStyleSheet("background-color: #f0f4c3; font-weight: bold; padding: 8px;")
        self.btn_search_web.clicked.connect(self._open_google_search); web_layout.addWidget(self.btn_search_web)
        self.pasted_web_text = QPlainTextEdit(); self.pasted_web_text.setPlaceholderText("Paste the page text here.")
        web_layout.addWidget(self.pasted_web_text, 1)
        btn_use_paste = QPushButton("Extract components from pasted text")
        btn_use_paste.clicked.connect(self._extract_pasted_web_text); web_layout.addWidget(btn_use_paste)
        self.tabs.addTab(self.tab_web, "Internet (Text)")

        self.tab_visual = QWidget(); vis_layout = QVBoxLayout(self.tab_visual)
        form_vis = QFormLayout(); self.combo_vis_source = QComboBox()
        self.combo_vis_source.addItems(["Local Library (eBooks/Figures)", "My browser (Google Images)"])
        self.combo_vis_source.currentTextChanged.connect(self._on_vis_source_changed)
        form_vis.addRow("Search Source:", self.combo_vis_source)
        self.query_vis = QLineEdit(); self.query_vis.setPlaceholderText("Keyword for web search (e.g., Sandstone XPL)")
        form_vis.addRow("Internet Keyword:", self.query_vis); vis_layout.addLayout(form_vis)
        vis_layout.addWidget(QLabel("For a web image: open Google Images, save the photo you want, then insert that file to correlate it."))
        self.btn_open_images = QPushButton("Open Google Images"); self.btn_open_images.clicked.connect(self._open_google_images)
        vis_layout.addWidget(self.btn_open_images)
        self.btn_vis_search = QPushButton("Compare Image")
        self.btn_vis_search.setStyleSheet("background-color: #e1bee7; font-weight: bold; padding: 8px;")
        self.btn_vis_search.clicked.connect(self._do_visual_search); vis_layout.addWidget(self.btn_vis_search)
        self.tabs.addTab(self.tab_visual, "Visual Match (Image)")

        layout.addWidget(QLabel("<b>Detected Components (Check to add):</b>"))
        self.results_list = QListWidget(); layout.addWidget(self.results_list, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _extract_terms(self, text, source_name):
        if not text: return
        text = text.lower()
        for term, pattern in COMPONENT_GLOSSARY.items():
            if re.search(pattern, text):
                found = False
                for i in range(self.results_list.count()):
                    item = self.results_list.item(i)
                    if item.data(Qt.ItemDataRole.UserRole) == term:
                        item.setText(f"{term} (Found in: {item.toolTip()}, {source_name})")
                        item.setToolTip(f"{item.toolTip()}, {source_name}")
                        found = True
                        break
                if not found:
                    item = QListWidgetItem(f"{term} (Found in: {source_name})")
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Checked)
                    item.setData(Qt.ItemDataRole.UserRole, term)
                    item.setToolTip(source_name)
                    self.results_list.addItem(item)

    def _do_search_library(self):
        keyword = self.query_lib.text().strip()
        if not keyword: return
        selected_book_id = self.combo_books.currentData()
        selected_book_text = self.combo_books.currentText()
        try:
            hits = self.ref_service.search(keyword, only_active=True, limit=50)
            if selected_book_id:
                code = selected_book_text.split(":")[0]
                hits = [h for h in hits if h.get("reference_code") == code]
            if not hits:
                QMessageBox.information(self, "No Results", "No text found matching this keyword."); return
            for hit in hits:
                self._extract_terms(hit["text"], hit["reference_code"])
        except Exception as exc:
            QMessageBox.critical(self, "Search Error", str(exc))

    def _open_google_search(self):
        term = self.query_web.text().strip()
        if not term:
            QMessageBox.warning(self, "Missing Keyword", "Please enter a search term."); return
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(term + " geology"))

    def _extract_pasted_web_text(self):
        text = self.pasted_web_text.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "No Text", "Paste the page text first."); return
        before = self.results_list.count()
        self._extract_terms(text, "Google (pasted)")
        added = self.results_list.count() - before
        QMessageBox.information(self, "Internet (Text)",
            f"Found {added} component(s) in the pasted text." if added else "No glossary components were found in the pasted text.")

    def _on_vis_source_changed(self, text):
        self.btn_vis_search.setText("Insert image and compare" if "browser" in text else "Compare Image")

    def _open_google_images(self):
        term = self.query_vis.text().strip()
        if not term:
            QMessageBox.warning(self, "Missing Keyword", "Please enter an Internet Keyword."); return
        webbrowser.open("https://www.google.com/search?tbm=isch&q=" + urllib.parse.quote(term))

    def _color_histogram(self, image):
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
        cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
        return hist

    def _insert_image_and_compare(self, target_hist, term):
        path, _ = QFileDialog.getOpenFileName(self, "Insert the image to correlate", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)")
        if not path: return
        comp_img = cv2.imread(path)
        if comp_img is None:
            QMessageBox.warning(self, "Unreadable Image", "That file could not be opened as an image."); return
        score = cv2.compareHist(target_hist, self._color_histogram(comp_img), cv2.HISTCMP_CORREL)
        self._extract_terms(term or os.path.basename(path), f"Inserted image ({score * 100:.1f}%)")
        QMessageBox.information(self, "Visual Match", f"Correlation with the inserted image: {score * 100:.1f}%.")

    def _do_visual_search(self):
        if not self.current_image_path or not os.path.exists(self.current_image_path):
            QMessageBox.warning(self, "Error", "No image available to compare."); return
        source = self.combo_vis_source.currentText()
        term = self.query_vis.text().strip()
        if "browser" in source and not term:
            QMessageBox.warning(self, "Missing Keyword", "Please enter an Internet Keyword."); return
        target_img = cv2.imread(self.current_image_path)
        if target_img is None: return
        target_hist = self._color_histogram(target_img)
        self.btn_vis_search.setText("Comparing..."); self.btn_vis_search.setEnabled(False); QApplication.processEvents()
        try:
            if "Local" in source:
                ref_imgs = self.session.query(ReferenceImage).all()
                matches = []
                for ref in ref_imgs:
                    if not ref.image_path or not os.path.exists(ref.image_path): continue
                    comp_img = cv2.imread(ref.image_path)
                    if comp_img is None: continue
                    score = cv2.compareHist(target_hist, self._color_histogram(comp_img), cv2.HISTCMP_CORREL)
                    matches.append((score, ref))
                matches.sort(key=lambda x: x[0], reverse=True)
                top_matches = matches[:3]
                for score, ref in top_matches:
                    text_to_scan = (ref.caption_text or "") + " " + (ref.components or "")
                    self._extract_terms(text_to_scan, f"Local ({score*100:.1f}%)")
                QMessageBox.information(self, "Visual Match", f"Found {len(top_matches)} similar local images.")
            else:
                self._insert_image_and_compare(target_hist, term)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Visual search failed:\n{exc}")
        finally:
            self._on_vis_source_changed(self.combo_vis_source.currentText())
            self.btn_vis_search.setEnabled(True)

    def get_selected_components(self):
        selected = []
        for i in range(self.results_list.count()):
            item = self.results_list.item(i)
            if item.flags() & Qt.ItemFlag.ItemIsUserCheckable and item.checkState() == Qt.CheckState.Checked:
                selected.append(item.data(Qt.ItemDataRole.UserRole))
        return selected


# =========================================================
# Main Workspace Window
# =========================================================
# Engine keys used by the "Mark as Final" combo
_SCHEME_LABELS = {
    "wentworth_1922":       "Wentworth (1922)",
    "folk_1974":            "Folk (1974) — Sandstone",
    "dott_1964":            "Dott (1964) — Sandstone",
    "dunham_1962":          "Dunham (1962) — Carbonate",
    "embry_klovan_1971":    "Embry & Klovan (1971)",
    "folk_carbonate_1962":  "Folk (1959/1962) — Carbonate",
    "schmid_1981":          "Schmid (1981) — Volcaniclastic",
    "evaporite_mineralogic":"Evaporite",
}


class AnalysisDetailWindow(QDialog):
    def __init__(self, analysis_id: int, parent=None):
        super().__init__(parent)
        self.analysis_id = analysis_id
        self.setWindowTitle("Petrographic Analysis Workspace")
        self.resize(1250, 880)

        self.session = SessionLocal()
        self.repo = PetrographicDataRepository(self.session)
        self.classification_service = ClassificationService(self.session)

        self.current_image_record = None
        self.microns_per_pixel = None
        self.display_scale_factor = 1.0

        self._build_ui()
        self._load_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self.header_label = QLabel()
        self.header_label.setStyleSheet("font-size: 14pt; font-weight: bold; background: #eef2f5; padding: 10px;")
        layout.addWidget(self.header_label)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self._build_components_tab()
        self._build_texture_tab()
        self._build_image_tab()
        self._build_classification_tab()

        btn_close = QPushButton("Close Workspace")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

    def _load_data(self):
        analysis = self.session.query(PetrographicAnalysis).get(self.analysis_id)
        if not analysis:
            self.reject(); return
        sample_text = f"Sample ID: {analysis.sample_id}" if analysis.sample_id else "Independent Analysis"
        self.header_label.setText(f"Analysis: {analysis.analysis_code}  |  {sample_text}  |  Image Set ID: {analysis.image_set_id}")
        self._refresh_components_table()
        self._load_texture_form()
        self._load_image_assistant(analysis.image_set_id)
        self._load_classification()

    # =====================================================
    # TAB 1: COMPONENTS
    # =====================================================
    def _build_components_tab(self):
        tab = QWidget(); layout = QVBoxLayout(tab)
        form_group = QGroupBox("Add Component Manually")
        form_layout = QHBoxLayout(form_group)
        self.comp_name = QLineEdit(); self.comp_name.setPlaceholderText("e.g., Quartz")
        self.comp_cat = QComboBox(); self.comp_cat.addItems(["Framework", "Matrix", "Cement", "Pore", "Fossil", "Accessory"])
        self.comp_pct = QDoubleSpinBox(); self.comp_pct.setRange(0.0, 100.0); self.comp_pct.setSuffix(" %")
        btn_add = QPushButton("Add"); btn_add.clicked.connect(self._on_add_component)
        form_layout.addWidget(QLabel("Name:")); form_layout.addWidget(self.comp_name, 2)
        form_layout.addWidget(QLabel("Category:")); form_layout.addWidget(self.comp_cat)
        form_layout.addWidget(QLabel("Percentage:")); form_layout.addWidget(self.comp_pct)
        form_layout.addWidget(btn_add); layout.addWidget(form_group)
        
        self.comp_table = QTableWidget(0, 5)
        self.comp_table.setHorizontalHeaderLabels(["Component", "Category", "Percentage", "Source", "ID"])
        self.comp_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        # ENABLE MULTI-SELECTION
        self.comp_table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.comp_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.comp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.comp_table.setColumnHidden(4, True)
        layout.addWidget(self.comp_table, 1)
        
        action_layout = QHBoxLayout()
        btn_edit = QPushButton("Edit Selected Component"); btn_edit.clicked.connect(self._on_edit_component)
        btn_del = QPushButton("Delete Selected Component(s)"); btn_del.clicked.connect(self._on_delete_component)
        btn_del_auto = QPushButton("🗑️ Delete All Auto-Generated"); btn_del_auto.setStyleSheet("color: #b71c1c;")
        btn_del_auto.clicked.connect(self._on_delete_auto)
        action_layout.addWidget(btn_edit); action_layout.addWidget(btn_del)
        action_layout.addStretch(); action_layout.addWidget(btn_del_auto)
        layout.addLayout(action_layout)
        self.tabs.addTab(tab, "Minerals & Components")

    def _refresh_components_table(self):
        comps = self.repo.get_components(self.analysis_id)
        self.comp_table.setRowCount(len(comps))
        for row, c in enumerate(comps):
            self.comp_table.setItem(row, 0, QTableWidgetItem(c.name))
            self.comp_table.setItem(row, 1, QTableWidgetItem(c.category))
            pct_text = f"{c.percentage:.1f}%" if c.percentage is not None else "Unmeasured"
            self.comp_table.setItem(row, 2, QTableWidgetItem(pct_text))
            source_text = "Auto" if getattr(c, 'source', 'manual') == 'auto' else "Manual"
            source_item = QTableWidgetItem(source_text)
            if source_text == "Auto": source_item.setForeground(QColor("#1565c0"))
            self.comp_table.setItem(row, 3, source_item)
            self.comp_table.item(row, 2).setData(Qt.ItemDataRole.UserRole, c.id)

    def _on_add_component(self):
        if not self.comp_name.text().strip(): return
        self.repo.add_component(self.analysis_id, self.comp_name.text().strip(),
                                self.comp_cat.currentText(), self.comp_pct.value(), source="manual")
        self.comp_name.clear(); self._refresh_components_table()

    def _on_edit_component(self):
        selected_rows = self.comp_table.selectionModel().selectedRows()
        if len(selected_rows) != 1:
            QMessageBox.information(self, "Selection", "Please select exactly one component to edit.")
            return
            
        row = selected_rows[0].row()
        comp_id = self.comp_table.item(row, 2).data(Qt.ItemDataRole.UserRole)
        pct_text = self.comp_table.item(row, 2).text()
        pct_val = None if pct_text == "Unmeasured" else float(pct_text.replace("%", "").strip())
        
        dlg = EditComponentDialog(self.comp_table.item(row, 0).text(),
                                  self.comp_table.item(row, 1).text(), pct_val, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            n, c, p = dlg.get_data()
            self.repo.update_component(comp_id, n, c, p)
            self._refresh_components_table()

    def _on_delete_component(self):
        selected_rows = self.comp_table.selectionModel().selectedRows()
        if not selected_rows:
            return
            
        comp_ids = []
        for index in selected_rows:
            row = index.row()
            comp_id = self.comp_table.item(row, 2).data(Qt.ItemDataRole.UserRole)
            if comp_id is not None:
                comp_ids.append(comp_id)
                
        if not comp_ids:
            return

        msg = "Remove this component?" if len(comp_ids) == 1 else f"Remove these {len(comp_ids)} selected components?"
        if QMessageBox.question(self, "Delete", msg,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.repo.delete_components(comp_ids)
            self._refresh_components_table()

    def _on_delete_auto(self):
        auto_comps = [c for c in self.repo.get_components(self.analysis_id) if getattr(c, 'source', 'manual') == 'auto']
        if not auto_comps:
            QMessageBox.information(self, "Clean", "No auto-generated components to delete."); return
        reply = QMessageBox.question(self, "Delete Auto-Generated",
            f"Are you sure you want to delete all {len(auto_comps)} auto-generated components?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.repo.delete_components([c.id for c in auto_comps])
            self._refresh_components_table()

    # =====================================================
    # TAB 2: TEXTURE
    # =====================================================
    def _build_texture_tab(self):
        tab = QWidget(); layout = QVBoxLayout(tab)
        form_group = QGroupBox("Rock Fabric & Texture"); form = QFormLayout(form_group)
        self.tex_grain = QLineEdit(); form.addRow("Grain Size:", self.tex_grain)
        self.tex_sorting = QComboBox()
        self.tex_sorting.addItems(["", "Very well sorted", "Well sorted", "Moderately sorted", "Poorly sorted", "Very poorly sorted"])
        self.tex_sorting.setEditable(True); form.addRow("Sorting:", self.tex_sorting)
        self.tex_roundness = QComboBox()
        self.tex_roundness.addItems(["", "Well rounded", "Rounded", "Sub-rounded", "Sub-angular", "Angular", "Very angular"])
        self.tex_roundness.setEditable(True); form.addRow("Roundness:", self.tex_roundness)
        self.tex_matrix = QDoubleSpinBox(); self.tex_matrix.setRange(0, 100); self.tex_matrix.setSuffix(" %")
        form.addRow("Matrix %:", self.tex_matrix)
        self.tex_cement = QDoubleSpinBox(); self.tex_cement.setRange(0, 100); self.tex_cement.setSuffix(" %")
        form.addRow("Cement %:", self.tex_cement)
        self.tex_porosity = QDoubleSpinBox(); self.tex_porosity.setRange(0, 100); self.tex_porosity.setSuffix(" %")
        form.addRow("Porosity %:", self.tex_porosity)
        layout.addWidget(form_group)
        btn_save = QPushButton("Save Texture Data"); btn_save.setMinimumHeight(35)
        btn_save.clicked.connect(self._on_save_texture)
        layout.addWidget(btn_save); layout.addStretch()
        self.tabs.addTab(tab, "Texture & Fabric")

    def _load_texture_form(self):
        tex = self.repo.get_texture(self.analysis_id)
        if tex:
            self.tex_grain.setText(tex.grain_size_desc or "")
            self.tex_sorting.setCurrentText(tex.sorting or "")
            self.tex_roundness.setCurrentText(tex.roundness or "")
            self.tex_matrix.setValue(tex.matrix_percent or 0.0)
            self.tex_cement.setValue(tex.cement_percent or 0.0)
            self.tex_porosity.setValue(tex.porosity_percent or 0.0)

    def _on_save_texture(self):
        self.repo.save_texture(self.analysis_id,
            grain_size_desc=self.tex_grain.text().strip() or None,
            sorting=self.tex_sorting.currentText() or None,
            roundness=self.tex_roundness.currentText() or None,
            matrix_percent=self.tex_matrix.value(),
            cement_percent=self.tex_cement.value(),
            porosity_percent=self.tex_porosity.value())
        QMessageBox.information(self, "Saved", "Texture data saved successfully.")

    # =====================================================
    # TAB 3: IMAGE ASSISTANT
    # =====================================================
    def _build_image_tab(self):
        tab = QWidget(); layout = QVBoxLayout(tab)
        dash_group = QGroupBox("Image Assistant & Computer Vision Tools")
        dash_layout = QHBoxLayout(dash_group)
        self.lbl_calib = QLabel("Calibration: Unknown")
        self.lbl_calib.setStyleSheet("font-weight: bold; color: #b71c1c;")
        btn_auto_comp = QPushButton("🤖 Auto-Recognize Components")
        btn_auto_comp.setStyleSheet("background-color: #e3f2fd; font-weight: bold;")
        btn_auto_comp.clicked.connect(self._on_suggest_clicked)
        btn_porosity = QPushButton("Auto-Porosity"); btn_porosity.clicked.connect(self._on_auto_porosity)
        self.btn_apply_porosity = QPushButton("Apply Porosity ->"); self.btn_apply_porosity.setEnabled(False)
        self.btn_apply_porosity.clicked.connect(self._on_apply_porosity)
        btn_measure = QPushButton("Measure Grain Size"); btn_measure.clicked.connect(self._on_measure_clicked)
        dash_layout.addWidget(self.lbl_calib); dash_layout.addStretch()
        dash_layout.addWidget(btn_auto_comp); dash_layout.addWidget(btn_porosity)
        dash_layout.addWidget(self.btn_apply_porosity); dash_layout.addWidget(btn_measure)
        layout.addWidget(dash_group)
        self.canvas = InteractiveImageCanvas()
        self.canvas.line_drawn.connect(self._on_line_drawn)
        layout.addWidget(self.canvas, 1)
        self.tabs.addTab(tab, "Image Assistant")

    def _on_suggest_clicked(self):
        current_path = self.current_image_record.image_path if self.current_image_record else None
        dlg = AutoComponentRecognitionDialog(self.session, current_path, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            selected = dlg.get_selected_components()
            if not selected: return
            added_names = []
            for term in selected:
                cat = "Framework"
                if term == "Micrite": cat = "Matrix"
                elif term == "Sparite": cat = "Cement"
                elif term == "Bioclasts/Fossils": cat = "Fossil"
                self.repo.add_component(self.analysis_id, term, cat, None, source="auto")
                added_names.append(term)
            self._refresh_components_table()
            self.tabs.setCurrentWidget(self.tabs.widget(0))
            self.comp_table.scrollToBottom()
            QMessageBox.information(self, "Auto-Recognition Complete",
                f"Successfully added {len(added_names)} auto-generated component(s).\n"
                "Percentages are 'Unmeasured' until you edit them.")

    def _load_image_assistant(self, image_set_id: int):
        self.current_image_record = self.session.query(PetrographicImage).filter_by(
            image_set_id=image_set_id, polarization="XPL").first()
        if not self.current_image_record:
            self.canvas.setText("No XPL image found."); return
        pixmap = QPixmap(self.current_image_record.image_path)
        if pixmap.isNull():
            self.canvas.setText("Image missing on disk."); return
        self.canvas.set_image(pixmap)
        orig_w = self.current_image_record.width or pixmap.width()
        disp_w = self.canvas.pixmap().width() if self.canvas.pixmap() else orig_w
        if orig_w > 0:
            self.display_scale_factor = disp_w / orig_w
        if self.current_image_record.microns_per_pixel:
            self.microns_per_pixel = self.current_image_record.microns_per_pixel
            self.lbl_calib.setText(f"Calibration: {self.microns_per_pixel:.4g} µm/px")
            self.lbl_calib.setStyleSheet("font-weight: bold; color: #2e7d32;")
        else:
            self.lbl_calib.setText("Calibration: Missing (Go to Image Manager)")
            self.lbl_calib.setStyleSheet("font-weight: bold; color: #b71c1c;")

    def _on_measure_clicked(self):
        if not self.microns_per_pixel:
            QMessageBox.warning(self, "Calibration Required",
                "You must calibrate this image in the Image Manager first."); return
        QMessageBox.information(self, "Grain Size", "Click and drag a line across the grain on the image.")
        self.canvas.set_measuring_mode(True)

    def _on_line_drawn(self, display_pixels: float):
        self.canvas.set_measuring_mode(False)
        original_pixels = display_pixels / self.display_scale_factor
        size_microns = original_pixels * self.microns_per_pixel
        size_mm = size_microns / 1000.0
        wentworth = ClassificationService.classify_wentworth(size_mm)
        desc = f"{wentworth['class']} ({size_mm:.3f} mm)"
        QMessageBox.information(self, "Measurement Complete",
            f"Grain size: {desc}\nWentworth: {wentworth['class']}")
        self.tex_grain.setText(desc)
        self.cls_grain_mm.setValue(size_mm)
        self.tabs.setCurrentWidget(self.tabs.widget(1))

    def _on_auto_porosity(self):
        if not self.current_image_record: return
        img = cv2.imread(self.current_image_record.image_path)
        if img is None: return
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([100, 50, 50]), np.array([140, 255, 255]))
        total_pixels = img.shape[0] * img.shape[1]
        self.calculated_porosity = (cv2.countNonZero(mask) / total_pixels) * 100.0
        QMessageBox.information(self, "Auto-Porosity Result",
            f"Detected Blue Pore Area: {self.calculated_porosity:.2f}%")
        self.btn_apply_porosity.setEnabled(True)

    def _on_apply_porosity(self):
        if hasattr(self, 'calculated_porosity'):
            self.tex_porosity.setValue(self.calculated_porosity)
            self.tabs.setCurrentWidget(self.tabs.widget(1))

    # =====================================================
    # TAB 4: CLASSIFICATION ENGINE
    # =====================================================
    def _build_classification_tab(self):
        tab = QWidget()
        main_layout = QVBoxLayout(tab)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # -------- LEFT: inputs --------
        left_scroll = QScrollArea(); left_scroll.setWidgetResizable(True)
        left_widget = QWidget(); left_layout = QVBoxLayout(left_widget)

        fam_group = QGroupBox("Rock Family (primary classification)")
        fam_layout = QHBoxLayout(fam_group)
        self.cls_family = QComboBox()
        self.cls_family.addItems([
            "Clastic (Detrital)", "Carbonate", "Chemical / Evaporitic",
            "Biogenic / Organic", "Siliceous / Phosphatic",
            "Mixed / Other", "Volcaniclastic",
        ])
        fam_layout.addWidget(QLabel("Family:")); fam_layout.addWidget(self.cls_family, 1)
        left_layout.addWidget(fam_group)

        grp_qfl = QGroupBox("Clastic composition (Q‑F‑L)"); qfl = QFormLayout(grp_qfl)
        self.cls_quartz = QDoubleSpinBox(); self.cls_quartz.setRange(0, 100); self.cls_quartz.setSuffix(" %")
        self.cls_feldspar = QDoubleSpinBox(); self.cls_feldspar.setRange(0, 100); self.cls_feldspar.setSuffix(" %")
        self.cls_lithic = QDoubleSpinBox(); self.cls_lithic.setRange(0, 100); self.cls_lithic.setSuffix(" %")
        self.cls_matrix = QDoubleSpinBox(); self.cls_matrix.setRange(0, 100); self.cls_matrix.setSuffix(" %")
        qfl.addRow("Quartz (Q):", self.cls_quartz)
        qfl.addRow("Feldspar (F):", self.cls_feldspar)
        qfl.addRow("Lithic (L):", self.cls_lithic)
        qfl.addRow("Matrix:", self.cls_matrix)
        left_layout.addWidget(grp_qfl)

        grp_carb = QGroupBox("Carbonate allochems & orthochems"); carb = QFormLayout(grp_carb)
        self.cls_ooids = QDoubleSpinBox(); self.cls_ooids.setRange(0, 100); self.cls_ooids.setSuffix(" %")
        self.cls_peloids = QDoubleSpinBox(); self.cls_peloids.setRange(0, 100); self.cls_peloids.setSuffix(" %")
        self.cls_intraclasts = QDoubleSpinBox(); self.cls_intraclasts.setRange(0, 100); self.cls_intraclasts.setSuffix(" %")
        self.cls_bioclasts = QDoubleSpinBox(); self.cls_bioclasts.setRange(0, 100); self.cls_bioclasts.setSuffix(" %")
        self.cls_micrite = QDoubleSpinBox(); self.cls_micrite.setRange(0, 100); self.cls_micrite.setSuffix(" %")
        self.cls_sparite = QDoubleSpinBox(); self.cls_sparite.setRange(0, 100); self.cls_sparite.setSuffix(" %")
        carb.addRow("Ooids:", self.cls_ooids)
        carb.addRow("Peloids:", self.cls_peloids)
        carb.addRow("Intraclasts:", self.cls_intraclasts)
        carb.addRow("Bioclasts:", self.cls_bioclasts)
        carb.addRow("Micrite:", self.cls_micrite)
        carb.addRow("Sparite:", self.cls_sparite)
        left_layout.addWidget(grp_carb)

        grp_tex = QGroupBox("Texture / grain size"); tex = QFormLayout(grp_tex)
        self.cls_grain_mm = QDoubleSpinBox(); self.cls_grain_mm.setRange(0, 2000); self.cls_grain_mm.setDecimals(4); self.cls_grain_mm.setSuffix(" mm")
        self.cls_coarse_pct = QDoubleSpinBox(); self.cls_coarse_pct.setRange(0, 100); self.cls_coarse_pct.setSuffix(" % (>2 mm)")
        self.cls_fabric = QComboBox(); self.cls_fabric.addItems(["", "Baffling", "Binding", "Framework", "None"])
        tex.addRow("Mean grain size:", self.cls_grain_mm)
        tex.addRow("Allochems >2 mm:", self.cls_coarse_pct)
        tex.addRow("Biotic fabric:", self.cls_fabric)
        left_layout.addWidget(grp_tex)

        grp_volc = QGroupBox("Volcaniclastic"); volc = QFormLayout(grp_volc)
        self.cls_pyroclast_mm = QDoubleSpinBox(); self.cls_pyroclast_mm.setRange(0, 5000); self.cls_pyroclast_mm.setDecimals(2); self.cls_pyroclast_mm.setSuffix(" mm")
        self.cls_pyroclast_comp = QComboBox(); self.cls_pyroclast_comp.addItems(["", "Vitric", "Crystal", "Lithic"])
        self.cls_pyroclast_genesis = QComboBox(); self.cls_pyroclast_genesis.addItems(["", "Pyroclastic", "Epiclastic", "Autoclastic"])
        volc.addRow("Pyroclast size:", self.cls_pyroclast_mm)
        volc.addRow("Composition:", self.cls_pyroclast_comp)
        volc.addRow("Genesis:", self.cls_pyroclast_genesis)
        left_layout.addWidget(grp_volc)

        grp_evap = QGroupBox("Evaporite"); evap = QFormLayout(grp_evap)
        self.cls_evap_mineral = QComboBox()
        self.cls_evap_mineral.addItems(["", "Gypsum", "Anhydrite", "Halite", "Sylvite", "Carnallite", "Mixed"])
        self.cls_evap_texture = QComboBox()
        self.cls_evap_texture.addItems(["", "Crystalline", "Laminated", "Nodular", "Enterolithic", "Chicken-wire"])
        evap.addRow("Dominant mineral:", self.cls_evap_mineral)
        evap.addRow("Texture:", self.cls_evap_texture)
        left_layout.addWidget(grp_evap)

        left_layout.addStretch()
        left_scroll.setWidget(left_widget)

        # -------- RIGHT: results + final classification --------
        right = QWidget(); right_layout = QVBoxLayout(right)

        btn_row = QHBoxLayout()
        self.btn_run_class = QPushButton("▶ Run All Classifications")
        self.btn_run_class.setStyleSheet(
            "background-color: #fff9c4; font-weight: bold; padding: 10px; font-size: 12pt;")
        self.btn_run_class.clicked.connect(self._on_classify_clicked)
        btn_load_qfl = QPushButton("Auto-fill from Components")
        btn_load_qfl.clicked.connect(self._on_autofill_from_components)
        btn_row.addWidget(self.btn_run_class, 2)
        btn_row.addWidget(btn_load_qfl, 1)
        right_layout.addLayout(btn_row)

        self.classification_results = QTextEdit()
        self.classification_results.setReadOnly(True)
        self.classification_results.setStyleSheet(
            "background-color: #fafafa; font-size: 11pt; padding: 12px;")
        right_layout.addWidget(self.classification_results, 1)

        # --- NEW: final classification selector ---
        final_group = QGroupBox("Final Classification (used in reports & next stages)")
        final_layout = QVBoxLayout(final_group)

        final_row = QHBoxLayout()
        final_row.addWidget(QLabel("Authoritative name:"))
        self.cls_final_combo = QComboBox()
        self.cls_final_combo.setMinimumWidth(260)
        final_row.addWidget(self.cls_final_combo, 1)
        self.btn_set_final = QPushButton("✔ Mark as Final")
        self.btn_set_final.setStyleSheet(
            "background-color: #c8e6c9; font-weight: bold; padding: 6px;")
        self.btn_set_final.clicked.connect(self._on_set_final)
        final_row.addWidget(self.btn_set_final)
        final_layout.addLayout(final_row)

        promote_row = QHBoxLayout()
        self.lbl_final_status = QLabel("No final classification yet.")
        self.lbl_final_status.setStyleSheet("color: #b71c1c; font-style: italic;")
        promote_row.addWidget(self.lbl_final_status, 1)
        self.btn_promote = QPushButton("→ Promote to Sample Lithology")
        self.btn_promote.setStyleSheet("padding: 6px;")
        self.btn_promote.clicked.connect(self._on_promote_to_sample)
        promote_row.addWidget(self.btn_promote)
        final_layout.addLayout(promote_row)

        right_layout.addWidget(final_group)

        splitter.addWidget(left_scroll)
        splitter.addWidget(right)
        splitter.setSizes([470, 720])
        main_layout.addWidget(splitter)
        self.tabs.addTab(tab, "Classification")

    # ---------------- helpers for the Classification tab ----------------
    def _on_autofill_from_components(self):
        comps = self.repo.get_components(self.analysis_id)
        agg = {}
        for c in comps:
            if c.percentage is None: continue
            key = c.name.strip().lower()
            agg[key] = agg.get(key, 0.0) + float(c.percentage)

        def g(*names):
            return sum(agg.get(n, 0.0) for n in names)

        self.cls_quartz.setValue(g("quartz"))
        self.cls_feldspar.setValue(g("feldspar", "plagioclase", "k-feldspar"))
        self.cls_lithic.setValue(g("lithic fragments", "lithics", "lithic"))
        self.cls_matrix.setValue(g("matrix", "clay matrix"))
        self.cls_ooids.setValue(g("ooids"))
        self.cls_peloids.setValue(g("peloids"))
        self.cls_intraclasts.setValue(g("intraclasts"))
        self.cls_bioclasts.setValue(g("bioclasts/fossils", "bioclasts", "fossils"))
        self.cls_micrite.setValue(g("micrite"))
        self.cls_sparite.setValue(g("sparite"))
        QMessageBox.information(self, "Auto-fill",
            "Composition fields were populated from the minerals/components table.\n"
            "Review the values before running classification.")

    def _load_classification(self):
        if not hasattr(self, 'classification_results'):
            return
        analysis = self.session.query(PetrographicAnalysis).get(self.analysis_id)
        if not analysis or not analysis.classification:
            return
        c = analysis.classification
        display = {
            "Wentworth (1922)":              c.wentworth_class,
            "Folk (1974) — Sandstone":       c.folk_name,
            "Dott (1964) — Sandstone":       c.dott_name,
            "Dunham (1962) — Carbonate":     c.dunham_name,
            "Embry & Klovan (1971)":         c.embry_klovan_name,
            "Folk (1959/1962) — Carbonate":  c.folk_carbonate_name,
            "Schmid (1981) — Volcaniclastic":c.schmid_name,
            "Evaporite (mineralogical)":     c.evaporite_name,
        }
        self.classification_results.setHtml(
            self._render_classification_html(display,
                                             justification=c.justification,
                                             final_name=c.final_name,
                                             final_scheme=c.final_scheme)
        )
        self._refresh_final_combo()
        self._refresh_final_status()

    def _on_classify_clicked(self):
        inputs = {
            "family":             self.cls_family.currentText(),
            "quartz":             self.cls_quartz.value(),
            "feldspar":           self.cls_feldspar.value(),
            "lithic":             self.cls_lithic.value(),
            "matrix":             self.cls_matrix.value(),
            "ooids":              self.cls_ooids.value(),
            "peloids":            self.cls_peloids.value(),
            "intraclasts":        self.cls_intraclasts.value(),
            "bioclasts":          self.cls_bioclasts.value(),
            "micrite":            self.cls_micrite.value(),
            "sparite":            self.cls_sparite.value(),
            "grain_mm":           self.cls_grain_mm.value(),
            "coarse_pct":         self.cls_coarse_pct.value(),
            "fabric":             self.cls_fabric.currentText(),
            "pyroclast_mm":       self.cls_pyroclast_mm.value(),
            "pyroclast_comp":     self.cls_pyroclast_comp.currentText(),
            "pyroclast_genesis":  self.cls_pyroclast_genesis.currentText(),
            "evap_mineral":       self.cls_evap_mineral.currentText(),
            "evap_texture":       self.cls_evap_texture.currentText(),
        }
        try:
            payload = self.classification_service.classify_all(self.analysis_id, inputs)
            results = payload.get("results", {})
            warnings = payload.get("warnings", [])

            display = {}
            if "wentworth"      in results: display["Wentworth (1922)"]              = results["wentworth"]["class"]
            if "folk_sandstone" in results: display["Folk (1974) — Sandstone"]       = results["folk_sandstone"]["name"]
            if "dott"           in results: display["Dott (1964) — Sandstone"]       = results["dott"]["name"]
            if "dunham"         in results: display["Dunham (1962) — Carbonate"]     = results["dunham"]["name"]
            if "embry_klovan"   in results: display["Embry & Klovan (1971)"]         = results["embry_klovan"]["name"]
            if "folk_carbonate" in results: display["Folk (1959/1962) — Carbonate"]  = results["folk_carbonate"]["name"]
            if "schmid"         in results: display["Schmid (1981) — Volcaniclastic"]= results["schmid"]["name"]
            if "evaporite"      in results: display["Evaporite (mineralogical)"]     = results["evaporite"]["name"]

            html = self._render_classification_html(
                display,
                justification="\n".join(warnings) if warnings else None,
            )
            self.classification_results.setHtml(html)
            self._refresh_final_combo()
            self._refresh_final_status()
        except Exception as exc:
            QMessageBox.critical(self, "Classification Error", str(exc))

    def _render_classification_html(self, display: dict,
                                    justification: Optional[str] = None,
                                    final_name: Optional[str] = None,
                                    final_scheme: Optional[str] = None) -> str:
        html = "<h3 style='margin-top:0'>Classification Results</h3>"
        if final_name:
            html += (
                f"<p style='font-size:12pt;color:#2e7d32'>"
                f"<b>Final:</b> {final_name} "
                f"<span style='color:#555'>({_SCHEME_LABELS.get(final_scheme, final_scheme)})</span></p>"
            )
        if not display:
            html += "<p style='color:#b71c1c'>No scheme produced a result. Check that the relevant inputs are set.</p>"
        else:
            html += "<table cellspacing='6' cellpadding='4' width='100%'>"
            for scheme, value in display.items():
                if not value:
                    continue
                html += (
                    f"<tr><td style='color:#555; white-space:nowrap'><b>{scheme}</b></td>"
                    f"<td style='color:#1565c0; font-size:13pt;'><b>{value}</b></td></tr>"
                )
            html += "</table>"
        if justification:
            html += (
                f"<hr><p style='color:#555'><b>Notes / Justification</b><br>"
                f"<span style='white-space:pre-wrap'>{justification}</span></p>"
            )
        return html

    def _refresh_final_combo(self):
        """Populate the 'Mark as Final' combo with every non-empty scheme."""
        self.cls_final_combo.clear()
        analysis = self.session.query(PetrographicAnalysis).get(self.analysis_id)
        if not analysis or not analysis.classification:
            return
        c = analysis.classification
        mapping = [
            ("wentworth_1922",        c.wentworth_class),
            ("folk_1974",             c.folk_name),
            ("dott_1964",             c.dott_name),
            ("dunham_1962",           c.dunham_name),
            ("embry_klovan_1971",     c.embry_klovan_name),
            ("folk_carbonate_1962",   c.folk_carbonate_name),
            ("schmid_1981",           c.schmid_name),
            ("evaporite_mineralogic", c.evaporite_name),
        ]
        for scheme_key, name in mapping:
            if not name:
                continue
            label = _SCHEME_LABELS.get(scheme_key, scheme_key)
            self.cls_final_combo.addItem(f"{label} — {name}", scheme_key)
            # Preselect current final if any
            if c.final_scheme == scheme_key:
                self.cls_final_combo.setCurrentIndex(self.cls_final_combo.count() - 1)

    def _refresh_final_status(self):
        analysis = self.session.query(PetrographicAnalysis).get(self.analysis_id)
        if not analysis or not analysis.classification:
            self.lbl_final_status.setText("No final classification yet.")
            self.lbl_final_status.setStyleSheet("color:#b71c1c; font-style:italic;")
            return
        c = analysis.classification
        if c.final_name:
            self.lbl_final_status.setText(
                f"Final: {c.final_name}  ({_SCHEME_LABELS.get(c.final_scheme, c.final_scheme)})"
            )
            self.lbl_final_status.setStyleSheet("color:#2e7d32; font-weight:bold;")
        else:
            self.lbl_final_status.setText("No final classification yet.")
            self.lbl_final_status.setStyleSheet("color:#b71c1c; font-style:italic;")

    def _on_set_final(self):
        if self.cls_final_combo.count() == 0:
            QMessageBox.information(self, "No Results",
                "Run classifications first — there are no scheme results to choose from.")
            return
        scheme_key = self.cls_final_combo.currentData()
        name = self.classification_service.set_final_classification(
            self.analysis_id, scheme_key)
        if name:
            QMessageBox.information(self, "Final set",
                f"Final classification set to: {name}")
            self._load_classification()
        else:
            QMessageBox.warning(self, "Error",
                "Could not set the final classification. Try re-running classifications.")

    def _on_promote_to_sample(self):
        analysis = self.session.query(PetrographicAnalysis).get(self.analysis_id)
        if not analysis:
            return
        cls = analysis.classification
        if not cls or not cls.final_name:
            QMessageBox.information(self, "No Final",
                "Mark a classification as Final first.")
            return
        sample = analysis.sample
        if not sample and analysis.image_set and analysis.image_set.sample_id:
            from database.models import Sample
            sample = self.session.query(Sample).filter_by(
                id=analysis.image_set.sample_id).first()
        if not sample:
            QMessageBox.warning(self, "No Sample",
                "This analysis has no linked sample to promote to.")
            return

        overwrite = False
        if sample.lithology and sample.lithology != cls.final_name:
            reply = QMessageBox.question(
                self, "Overwrite?",
                f"Sample '{sample.sample_code}' already has lithology:\n"
                f"  {sample.lithology}\n\n"
                f"Replace with final classification '{cls.final_name}'?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            overwrite = (reply == QMessageBox.StandardButton.Yes)

        if self.classification_service.promote_to_sample(self.analysis_id, overwrite=overwrite):
            QMessageBox.information(self, "Promoted",
                f"Sample lithology updated to: {cls.final_name}")
        else:
            QMessageBox.warning(self, "Not promoted",
                "Nothing was changed (sample lithology already set, or no final name).")

    def closeEvent(self, event):
        self.session.close()
        super().closeEvent(event)