"""
GPRD - Reference Library page.

Manages the geological reference library:
    - Dynamic import for Book, Scientific Paper, Website
    - Edit metadata (Title, Authors, Publisher, Journal, DOI, etc.)
    - Filter by active / inactive and language (any code)
    - Toggle is_active, edit notes, change language
    - Extract figures from PDFs
    - Keyword search across all reference text
    - Delete a reference (with files)
    - Embedded ReferenceViewer for reading pages and viewing figures
"""

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIntValidator
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from repositories.reference_repository import ReferenceRepository
from services.reference_service import ReferenceService, ReferenceServiceError
from ui.pages.reference_viewer import ReferenceViewer


PDF_FILTER = "PDF files (*.pdf)"
HTML_FILTER = "HTML files (*.html *.htm)"

SOURCE_TYPE_CHOICES = ["Book", "Scientific paper", "Website"]

# Map UI friendly names to the exact DB constraint values
UI_TO_DB = {"Book": "book", "Scientific paper": "paper", "Website": "webpage"}
DB_TO_UI = {"book": "Book", "paper": "Scientific paper", "webpage": "Website"}

# =========================================================
# Language suggestions (free-text is also allowed)
# =========================================================

LANGUAGE_SUGGESTIONS: list[tuple[str, str]] = [
    ("en", "English"), ("fr", "French"), ("de", "German"),
    ("es", "Spanish"), ("pt", "Portuguese"), ("it", "Italian"),
    ("nl", "Dutch"), ("sv", "Swedish"), ("no", "Norwegian"),
    ("da", "Danish"), ("fi", "Finnish"), ("pl", "Polish"),
    ("cs", "Czech"), ("el", "Greek"), ("ru", "Russian"),
    ("uk", "Ukrainian"), ("ro", "Romanian"), ("hu", "Hungarian"),
    ("ar", "Arabic"), ("he", "Hebrew"), ("fa", "Persian"),
    ("tr", "Turkish"), ("ur", "Urdu"), ("kab", "Kabyle (Tamazight)"),
    ("tzm", "Central Atlas Tamazight"), ("shi", "Tachelhit"),
    ("zh", "Chinese"), ("ja", "Japanese"), ("ko", "Korean"),
    ("hi", "Hindi"), ("th", "Thai"), ("vi", "Vietnamese"),
    ("id", "Indonesian"), ("ms", "Malay"), ("other", "Other / unknown"),
]


def _populate_language_combo(combo: QComboBox, *, editable: bool = True, include_all: bool = False) -> None:
    combo.clear()
    if include_all:
        combo.addItem("All", None)
    for code, label in LANGUAGE_SUGGESTIONS:
        combo.addItem(f"{code} — {label}", code)
    combo.setEditable(editable)


def _parse_language_code(combo: QComboBox) -> str:
    idx = combo.currentIndex()
    if idx >= 0:
        data = combo.itemData(idx)
        if data:
            return str(data)
    text = combo.currentText().strip()
    if not text:
        return "other"
    if "—" in text:
        text = text.split("—", 1)[0].strip()
    text = text.lower()
    if len(text) < 2:
        return "other"
    return text[:16]


def _set_combo_language(combo: QComboBox, code: str) -> None:
    if not code:
        combo.setCurrentIndex(-1)
        return
    for i in range(combo.count()):
        if combo.itemData(i) == code:
            combo.setCurrentIndex(i)
            return
    combo.setCurrentText(code)


# =========================================================
# Dynamic Metadata Dialog
# =========================================================

class _MetadataDialog(QDialog):
    def __init__(self, default_title: str = "", fixed_source_type: Optional[str] = None, existing_ref=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Reference Metadata" if existing_ref else "Import Metadata")
        self.setModal(True)
        self.setMinimumWidth(600)
        self.result: Optional[dict] = None
        self.existing_ref = existing_ref

        layout = QVBoxLayout(self)

        # Top-level type selector
        self.type_combo = QComboBox()
        self.type_combo.addItems(SOURCE_TYPE_CHOICES)
        if fixed_source_type is not None:
            # Fixed type must be mapped from DB lowercase to UI capitalized
            ui_type = DB_TO_UI.get(fixed_source_type.lower(), "Book")
            self.type_combo.setCurrentText(ui_type)
            self.type_combo.setEnabled(False)

        top_form = QFormLayout()
        top_form.addRow("Reference Type:", self.type_combo)
        layout.addLayout(top_form)

        self.stack = QStackedWidget()
        self._build_book_page()
        self._build_paper_page()
        self._build_website_page()
        layout.addWidget(self.stack)

        self.type_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)

        # Common fields at the bottom
        common_form = QFormLayout()
        self.language_combo = QComboBox()
        _populate_language_combo(self.language_combo, editable=True)
        _set_combo_language(self.language_combo, "en")
        common_form.addRow("Language:", self.language_combo)

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(60)
        common_form.addRow("Notes:", self.notes_edit)

        layout.addLayout(common_form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.existing_ref:
            self._load_existing(self.existing_ref)
        else:
            if default_title:
                self.book_title.setText(default_title)
                self.paper_title.setText(default_title)
                self.web_title.setText(default_title)

    def _build_book_page(self):
        page = QWidget()
        form = QFormLayout(page)

        self.book_authors = QLineEdit()
        self.book_authors.setPlaceholderText("e.g. Nichols, G. *")
        
        self.book_year = QLineEdit()
        self.book_year.setValidator(QIntValidator(0, 9999))
        self.book_year.setPlaceholderText("e.g. 2009 *")
        
        self.book_title = QLineEdit()
        self.book_publisher = QLineEdit()
        self.book_publisher.setPlaceholderText("e.g. Wiley-Blackwell *")
        self.book_edition = QLineEdit()
        
        self.book_page_count = QLineEdit()
        self.book_page_count.setValidator(QIntValidator(0, 99999))
        self.book_page_count.setPlaceholderText("e.g. 450")
        
        self.book_isbn = QLineEdit()
        self.book_doi = QLineEdit()
        self.book_url = QLineEdit()

        form.addRow("Author(s) *:", self.book_authors)
        form.addRow("Year *:", self.book_year)
        form.addRow("Book Title *:", self.book_title)
        form.addRow("Publisher *:", self.book_publisher)
        form.addRow("Edition:", self.book_edition)
        form.addRow("Total Pages:", self.book_page_count)
        form.addRow("ISBN:", self.book_isbn)
        form.addRow("DOI:", self.book_doi)
        form.addRow("URL:", self.book_url)

        self.stack.addWidget(page)

    def _build_paper_page(self):
        page = QWidget()
        form = QFormLayout(page)

        self.paper_authors = QLineEdit()
        
        self.paper_year = QLineEdit()
        self.paper_year.setValidator(QIntValidator(0, 9999))
        self.paper_year.setPlaceholderText("e.g. 2010 *")
        
        self.paper_title = QLineEdit()
        self.paper_journal = QLineEdit()
        self.paper_journal.setPlaceholderText("e.g. Journal of Sedimentary Research *")
        self.paper_volume = QLineEdit()
        self.paper_issue = QLineEdit()
        self.paper_pages = QLineEdit()
        self.paper_pages.setPlaceholderText("e.g. 150-180")
        self.paper_doi = QLineEdit()
        self.paper_issn = QLineEdit()
        self.paper_url = QLineEdit()

        form.addRow("Author(s) *:", self.paper_authors)
        form.addRow("Year *:", self.paper_year)
        form.addRow("Article Title *:", self.paper_title)
        form.addRow("Journal Name *:", self.paper_journal)
        form.addRow("Volume:", self.paper_volume)
        form.addRow("Issue:", self.paper_issue)
        form.addRow("Page Range:", self.paper_pages)
        form.addRow("DOI:", self.paper_doi)
        form.addRow("ISSN:", self.paper_issn)
        form.addRow("URL:", self.paper_url)

        self.stack.addWidget(page)

    def _build_website_page(self):
        page = QWidget()
        form = QFormLayout(page)

        self.web_authors = QLineEdit()
        self.web_authors.setPlaceholderText("e.g. USGS *")
        
        self.web_year = QLineEdit()
        self.web_year.setValidator(QIntValidator(0, 9999))
        self.web_year.setPlaceholderText("e.g. 2023")
        
        self.web_title = QLineEdit()
        self.web_site_name = QLineEdit()
        self.web_url = QLineEdit()
        self.web_url.setPlaceholderText("https:// *")
        self.web_access_date = QLineEdit()
        self.web_access_date.setPlaceholderText("e.g. 07 November 2026 *")
        self.web_doi = QLineEdit()

        form.addRow("Organization / Author *:", self.web_authors)
        form.addRow("Publication Year:", self.web_year)
        form.addRow("Page Title *:", self.web_title)
        form.addRow("Website Name *:", self.web_site_name)
        form.addRow("URL *:", self.web_url)
        form.addRow("Access Date *:", self.web_access_date)
        form.addRow("DOI:", self.web_doi)

        self.stack.addWidget(page)

    def _load_existing(self, ref):
        # Robust case-insensitive matching for source_type
        source_type_lower = (ref.source_type or "book").lower()
        if "paper" in source_type_lower:
            idx = 1
        elif "web" in source_type_lower:
            idx = 2
        else:
            idx = 0
            
        self.type_combo.setCurrentIndex(idx)
        self.stack.setCurrentIndex(idx)

        if idx == 1: # Scientific paper
            self.paper_authors.setText(ref.authors or "")
            if ref.year: self.paper_year.setText(str(ref.year))
            self.paper_title.setText(ref.title or "")
            self.paper_journal.setText(ref.journal_name or "")
            self.paper_volume.setText(ref.volume or "")
            self.paper_issue.setText(ref.issue or "")
            self.paper_pages.setText(ref.page_range or "")
            self.paper_doi.setText(ref.doi or "")
            self.paper_issn.setText(ref.issn or "")
            self.paper_url.setText(ref.url or "")
        elif idx == 2: # Website
            self.web_authors.setText(ref.authors or "")
            if ref.year: self.web_year.setText(str(ref.year))
            self.web_title.setText(ref.title or "")
            self.web_site_name.setText(ref.publisher or "")
            self.web_url.setText(ref.url or "")
            self.web_access_date.setText(ref.access_date or "")
            self.web_doi.setText(ref.doi or "")
        else: # Book
            self.book_authors.setText(ref.authors or "")
            if ref.year: self.book_year.setText(str(ref.year))
            self.book_title.setText(ref.title or "")
            self.book_publisher.setText(ref.publisher or "")
            self.book_edition.setText(ref.edition or "")
            if ref.page_count: self.book_page_count.setText(str(ref.page_count))
            self.book_isbn.setText(ref.isbn or "")
            self.book_doi.setText(ref.doi or "")
            self.book_url.setText(ref.url or "")

        _set_combo_language(self.language_combo, ref.language or "en")
        self.notes_edit.setPlainText(ref.notes or "")

    def _accept(self):
        ui_type = self.type_combo.currentText()
        db_type = UI_TO_DB[ui_type]
        
        result = {
            "source_type": db_type,
            "language": _parse_language_code(self.language_combo),
            "metadata_verified": True,  # Automatically verified when saved
            "notes": self.notes_edit.toPlainText().strip() or None,
        }

        if ui_type == "Book":
            year_str = self.book_year.text().strip()
            year_val = int(year_str) if year_str else 0
            
            if not self.book_title.text().strip() or not self.book_publisher.text().strip() or not self.book_authors.text().strip() or year_val == 0:
                QMessageBox.warning(self, "Missing Mandatory Fields", "Please fill in Author, Year, Title, and Publisher.")
                return
                
            pages_str = self.book_page_count.text().strip()
            pages_val = int(pages_str) if pages_str else None
            
            result.update({
                "authors": self.book_authors.text().strip(),
                "year": year_val,
                "title": self.book_title.text().strip(),
                "publisher": self.book_publisher.text().strip(),
                "edition": self.book_edition.text().strip() or None,
                "page_count": pages_val,
                "isbn": self.book_isbn.text().strip() or None,
                "doi": self.book_doi.text().strip() or None,
                "url": self.book_url.text().strip() or None,
            })
        elif ui_type == "Scientific paper":
            year_str = self.paper_year.text().strip()
            year_val = int(year_str) if year_str else 0
            
            if not self.paper_title.text().strip() or not self.paper_journal.text().strip() or not self.paper_authors.text().strip() or year_val == 0:
                QMessageBox.warning(self, "Missing Mandatory Fields", "Please fill in Author, Year, Article Title, and Journal Name.")
                return
                
            result.update({
                "authors": self.paper_authors.text().strip(),
                "year": year_val,
                "title": self.paper_title.text().strip(),
                "journal_name": self.paper_journal.text().strip(),
                "volume": self.paper_volume.text().strip() or None,
                "issue": self.paper_issue.text().strip() or None,
                "page_range": self.paper_pages.text().strip() or None,
                "doi": self.paper_doi.text().strip() or None,
                "issn": self.paper_issn.text().strip() or None,
                "url": self.paper_url.text().strip() or None,
            })
        elif ui_type == "Website":
            if not self.web_title.text().strip() or not self.web_url.text().strip() or not self.web_authors.text().strip() or not self.web_access_date.text().strip():
                QMessageBox.warning(self, "Missing Mandatory Fields", "Please fill in Organization, Page Title, URL, and Access Date.")
                return
                
            year_str = self.web_year.text().strip()
            year_val = int(year_str) if year_str else None
                
            result.update({
                "authors": self.web_authors.text().strip(),
                "year": year_val,
                "title": self.web_title.text().strip(),
                "publisher": self.web_site_name.text().strip() or None,
                "url": self.web_url.text().strip(),
                "access_date": self.web_access_date.text().strip(),
                "doi": self.web_doi.text().strip() or None,
            })

        self.result = result
        self.accept()


# =========================================================
# Search dialog
# =========================================================

class _SearchDialog(QDialog):
    reference_selected = Signal(int)

    def __init__(self, service: ReferenceService, parent=None):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("Search reference text")
        self.resize(820, 520)

        layout = QVBoxLayout(self)

        search_row = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Enter a keyword…")
        self.query_edit.returnPressed.connect(self._do_search)
        search_row.addWidget(self.query_edit, 1)

        self.search_btn = QPushButton("Search")
        self.search_btn.clicked.connect(self._do_search)
        search_row.addWidget(self.search_btn)

        layout.addLayout(search_row)

        self.results_list = QListWidget()
        self.results_list.itemDoubleClicked.connect(self._on_result_double_clicked)
        layout.addWidget(self.results_list, 1)

        self.status_label = QLabel("Enter a keyword. Double-click a result to open it.")
        self.status_label.setStyleSheet("color: #536273; font-size: 9pt;")
        layout.addWidget(self.status_label)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

    def _do_search(self):
        query = self.query_edit.text().strip()
        if not query:
            return
        try:
            results = self.service.search(query, only_active=False, limit=200)
        except Exception as exc:
            QMessageBox.critical(self, "Search error", str(exc))
            return

        self.results_list.clear()
        for r in results:
            page_label = r["printed_page_number"] or r["pdf_page_index"]
            snippet = " ".join((r["text"] or "").split())[:140]
            label = f"[{r['reference_code']}] p.{page_label} — {snippet}…"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, (r["reference_code"], r["pdf_page_index"]))
            self.results_list.addItem(item)

        self.status_label.setText(f"{len(results)} result(s).")

    def _on_result_double_clicked(self, item):
        try:
            ref_code, _ = item.data(Qt.ItemDataRole.UserRole)
        except Exception:
            return
        ref = ReferenceRepository(self.service.session).get_by_code(ref_code)
        if ref is not None:
            self.reference_selected.emit(ref.id)


# =========================================================
# Main page
# =========================================================

class ReferencePage(QWidget):
    def __init__(self, session, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self.session = session
        self.service = ReferenceService(session)
        self.ref_repo = ReferenceRepository(session)

        self._current_ref_id: Optional[int] = None

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 15, 15, 15)
        root.setSpacing(10)

        # ---------- toolbar ----------
        toolbar = QHBoxLayout()
        self.btn_import_pdf = QPushButton("Import PDF")
        self.btn_import_html = QPushButton("Import HTML")
        self.btn_import_url = QPushButton("Import URL")
        self.btn_search = QPushButton("Search Text…")

        for b in (self.btn_import_pdf, self.btn_import_html, self.btn_import_url, self.btn_search):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(30)

        self.btn_delete = QPushButton("Delete Reference")
        self.btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete.setMinimumHeight(30)

        toolbar.addWidget(self.btn_import_pdf)
        toolbar.addWidget(self.btn_import_html)
        toolbar.addWidget(self.btn_import_url)
        toolbar.addSpacing(15)
        toolbar.addWidget(self.btn_search)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_delete)

        root.addLayout(toolbar)

        # ---------- splitter ----------
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- left panel ---
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        left_layout.addWidget(QLabel("<b>Filters</b>"))
        self.only_active_cb = QCheckBox("Only active references")
        self.only_active_cb.setChecked(False)
        left_layout.addWidget(self.only_active_cb)

        lang_row = QHBoxLayout()
        lang_row.addWidget(QLabel("Language:"))
        self.lang_combo = QComboBox()
        _populate_language_combo(self.lang_combo, editable=True, include_all=True)
        lang_row.addWidget(self.lang_combo, 1)
        left_layout.addLayout(lang_row)

        left_layout.addSpacing(6)
        left_layout.addWidget(QLabel("<b>References</b>"))
        self.ref_list = QListWidget()
        left_layout.addWidget(self.ref_list, 1)

        left_layout.addSpacing(6)
        left_layout.addWidget(QLabel("<b>Selected reference</b>"))
        self.active_cb = QCheckBox("Active in analysis / reports")
        left_layout.addWidget(self.active_cb)

        self.btn_edit_metadata = QPushButton("Edit Metadata (Title, Publisher, etc.)")
        self.btn_edit_metadata.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_edit_metadata.setStyleSheet("background-color: #E3F2FD; font-weight: bold;")
        left_layout.addWidget(self.btn_edit_metadata)

        sel_lang_row = QHBoxLayout()
        sel_lang_row.addWidget(QLabel("Language:"))
        self.selected_lang_combo = QComboBox()
        _populate_language_combo(self.selected_lang_combo, editable=True)
        sel_lang_row.addWidget(self.selected_lang_combo, 1)
        self.btn_apply_language = QPushButton("Apply")
        self.btn_apply_language.setCursor(Qt.CursorShape.PointingHandCursor)
        sel_lang_row.addWidget(self.btn_apply_language)
        left_layout.addLayout(sel_lang_row)

        left_layout.addWidget(QLabel("Notes:"))
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(90)
        left_layout.addWidget(self.notes_edit)

        self.btn_save_notes = QPushButton("Save Notes")
        self.btn_save_notes.setCursor(Qt.CursorShape.PointingHandCursor)
        left_layout.addWidget(self.btn_save_notes)

        self.btn_extract_figs = QPushButton("Extract Figures (PDF)")
        self.btn_extract_figs.setCursor(Qt.CursorShape.PointingHandCursor)
        left_layout.addWidget(self.btn_extract_figs)

        splitter.addWidget(left)

        # --- right panel: embedded viewer ---
        self.viewer = ReferenceViewer(self.session)
        splitter.addWidget(self.viewer)

        splitter.setSizes([360, 880])
        root.addWidget(splitter, 1)

        # ---------- signals ----------
        self.btn_import_pdf.clicked.connect(self._on_import_pdf)
        self.btn_import_html.clicked.connect(self._on_import_html)
        self.btn_import_url.clicked.connect(self._on_import_url)
        self.btn_search.clicked.connect(self._on_search)
        self.btn_delete.clicked.connect(self._on_delete)
        self.btn_save_notes.clicked.connect(self._on_save_notes)
        self.btn_apply_language.clicked.connect(self._on_apply_language)
        self.btn_extract_figs.clicked.connect(self._on_extract_figures)
        self.btn_edit_metadata.clicked.connect(self._on_edit_metadata)

        self.only_active_cb.toggled.connect(lambda _c: self._reload_list())
        self.lang_combo.currentIndexChanged.connect(lambda _i: self._reload_list())
        self.lang_combo.editTextChanged.connect(lambda _t: self._reload_list())
        self.ref_list.currentItemChanged.connect(self._on_ref_selected)
        self.ref_list.itemDoubleClicked.connect(self._on_edit_metadata)
        self.active_cb.toggled.connect(self._on_active_toggled)

        self._update_selected_ui_state()

    # =====================================================
    # Public API
    # =====================================================

    def refresh_data(self):
        self._reload_list()

    # =====================================================
    # List handling
    # =====================================================

    def _get_filter_language(self) -> Optional[str]:
        if self.lang_combo.currentIndex() == 0:
            return None
        code = self.lang_combo.currentData()
        if code:
            return str(code)
        text = self.lang_combo.currentText().strip()
        if not text or text.lower() == "all":
            return None
        if "—" in text:
            text = text.split("—", 1)[0].strip()
        text = text.lower()
        return text if len(text) >= 2 else None

    def _reload_list(self, select_id: Optional[int] = None):
        if select_id is None:
            select_id = self._current_ref_id

        only_active = self.only_active_cb.isChecked()
        language = self._get_filter_language()

        try:
            refs = self.ref_repo.filter(only_active=only_active, language=language)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        self.ref_list.blockSignals(True)
        self.ref_list.clear()

        for ref in refs:
            label = f"{ref.ref_code}  ·  {ref.language}  ·  {ref.title[:60]}" + ("…" if len(ref.title) > 60 else "")
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, ref.id)
            if not ref.is_active:
                item.setForeground(QColor("#888888"))
            self.ref_list.addItem(item)

        self.ref_list.blockSignals(False)

        restored = False
        if select_id is not None:
            for i in range(self.ref_list.count()):
                item = self.ref_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == select_id:
                    self.ref_list.setCurrentItem(item)
                    restored = True
                    break

        if not restored:
            if self.ref_list.count() > 0:
                self.ref_list.setCurrentRow(0)
            else:
                self._current_ref_id = None
                self.viewer.clear()
                self.notes_edit.clear()
                self.active_cb.blockSignals(True)
                self.active_cb.setChecked(False)
                self.active_cb.blockSignals(False)
                _set_combo_language(self.selected_lang_combo, "")
                self._update_selected_ui_state()

    def _on_ref_selected(self, current, previous):
        if current is None:
            self._current_ref_id = None
            self.viewer.clear()
            self.notes_edit.clear()
            self.active_cb.blockSignals(True)
            self.active_cb.setChecked(False)
            self.active_cb.blockSignals(False)
            _set_combo_language(self.selected_lang_combo, "")
            self._update_selected_ui_state()
            return

        ref_id = current.data(Qt.ItemDataRole.UserRole)
        self._current_ref_id = ref_id

        ref = self.ref_repo.get_by_id(ref_id)
        if ref is None:
            self.viewer.clear()
            return

        self.viewer.set_reference(ref_id)

        self.active_cb.blockSignals(True)
        self.active_cb.setChecked(bool(ref.is_active))
        self.active_cb.blockSignals(False)

        self.notes_edit.setPlainText(ref.notes or "")
        _set_combo_language(self.selected_lang_combo, ref.language)

        self._update_selected_ui_state()

    def _update_selected_ui_state(self):
        has = self._current_ref_id is not None
        self.active_cb.setEnabled(has)
        self.btn_edit_metadata.setEnabled(has)
        self.notes_edit.setEnabled(has)
        self.btn_save_notes.setEnabled(has)
        self.btn_delete.setEnabled(has)
        self.selected_lang_combo.setEnabled(has)
        self.btn_apply_language.setEnabled(has)
        self.btn_extract_figs.setEnabled(has)

    # =====================================================
    # Per-reference actions
    # =====================================================

    def _on_active_toggled(self, checked: bool):
        if self._current_ref_id is None:
            return
        try:
            self.ref_repo.set_active(self._current_ref_id, bool(checked))
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        self._reload_list(select_id=self._current_ref_id)

    def _on_edit_metadata(self, *args):
        # *args is added to accept the signal argument (item/checked) safely
        if self._current_ref_id is None:
            return
        ref = self.ref_repo.get_by_id(self._current_ref_id)
        if not ref:
            return

        dlg = _MetadataDialog(existing_ref=ref, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result is not None:
            try:
                self.ref_repo.update(self._current_ref_id, **dlg.result)
                QMessageBox.information(self, "Saved", "Reference metadata updated successfully.")
                self._reload_list(select_id=self._current_ref_id)
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def _on_save_notes(self, *args):
        if self._current_ref_id is None:
            return
        notes = self.notes_edit.toPlainText().strip() or None
        try:
            self.ref_repo.update(self._current_ref_id, notes=notes)
            QMessageBox.information(self, "Saved", "Notes saved.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_apply_language(self):
        if self._current_ref_id is None:
            return
        code = _parse_language_code(self.selected_lang_combo)
        try:
            self.ref_repo.update(self._current_ref_id, language=code)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        QMessageBox.information(self, "Language updated", f"Language set to {code}.")
        self._reload_list(select_id=self._current_ref_id)

    def _on_extract_figures(self):
        if self._current_ref_id is None:
            return
        ref = self.ref_repo.get_by_id(self._current_ref_id)
        if ref.source_type == "webpage":
            QMessageBox.warning(self, "Invalid", "Cannot extract figures from a webpage.")
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            count = self.service.extract_figures(self._current_ref_id)
            self.viewer.set_reference(self._current_ref_id)
            self.viewer.tabs.setCurrentIndex(1)
            QMessageBox.information(self, "Extraction Complete", f"Successfully extracted {count} figure(s).")
        except Exception as exc:
            self.session.rollback()
            QMessageBox.critical(self, "Error", str(exc))
        finally:
            QApplication.restoreOverrideCursor()

    def _on_delete(self):
        if self._current_ref_id is None:
            return
        ref = self.ref_repo.get_by_id(self._current_ref_id)
        if ref is None:
            return

        reply = QMessageBox.question(
            self, "Delete reference",
            f"Delete {ref.ref_code} — {ref.title}?\n\nThis will also remove the reference folder and all extracted pages, chunks, and figures.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.service.delete_reference(self._current_ref_id, delete_files=True)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        self._current_ref_id = None
        self.viewer.clear()
        self.notes_edit.clear()
        self._reload_list()

    # =====================================================
    # Import actions
    # =====================================================

    def _on_import_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", PDF_FILTER)
        if not path:
            return

        dlg = _MetadataDialog(default_title=Path(path).stem, fixed_source_type=None, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result is None:
            return

        meta = dlg.result
        try:
            ref = self.service.import_pdf(path, **meta)
        except ReferenceServiceError as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return

        QMessageBox.information(self, "Imported", f"{ref.ref_code} imported ({ref.page_count or 0} page(s), language {ref.language}).")
        self._reload_list(select_id=ref.id)

    def _on_import_html(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select HTML file", "", HTML_FILTER)
        if not path:
            return

        dlg = _MetadataDialog(default_title=Path(path).stem, fixed_source_type="Website", parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result is None:
            return

        meta = {k: v for k, v in dlg.result.items()}
        try:
            ref = self.service.import_html_file(path, **meta)
        except ReferenceServiceError as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return

        QMessageBox.information(self, "Imported", f"{ref.ref_code} imported (language {ref.language}).")
        self._reload_list(select_id=ref.id)

    def _on_import_url(self):
        url, ok = QInputDialog.getText(self, "Import URL", "Enter the page URL:")
        if not ok or not url:
            return

        dlg = _MetadataDialog(default_title=url, fixed_source_type="Website", parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result is None:
            return

        meta = {k: v for k, v in dlg.result.items()}
        try:
            ref = self.service.import_url(url, **meta)
        except ReferenceServiceError as exc:
            QMessageBox.critical(self, "URL import failed", f"{exc}\n\nIf the network is unavailable on this machine, save the page from your browser and use 'Import HTML' instead.")
            return
        except Exception as exc:
            QMessageBox.critical(self, "URL import failed", str(exc))
            return

        QMessageBox.information(self, "Imported", f"{ref.ref_code} imported (language {ref.language}).")
        self._reload_list(select_id=ref.id)

    # =====================================================
    # Search
    # =====================================================

    def _on_search(self):
        dlg = _SearchDialog(self.service, parent=self)
        dlg.reference_selected.connect(self._on_search_result_selected)
        dlg.exec()

    def _on_search_result_selected(self, ref_id: int):
        self.only_active_cb.blockSignals(True)
        self.only_active_cb.setChecked(False)
        self.only_active_cb.blockSignals(False)
        self.lang_combo.blockSignals(True)
        self.lang_combo.setCurrentIndex(0)
        self.lang_combo.blockSignals(False)
        self._reload_list(select_id=ref_id)


# =========================================================
# Standalone test entry point
# =========================================================

if __name__ == "__main__":
    from database.session import SessionLocal

    app = QApplication(sys.argv)
    session = SessionLocal()

    window = ReferencePage(session)
    window.setWindowTitle("Reference Library — standalone test")
    window.resize(1300, 850)
    window.show()

    exit_code = app.exec()
    session.close()
    sys.exit(exit_code)