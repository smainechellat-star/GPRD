"""
GPRD - Reference viewer widget.

Displays one bibliographic reference:
    - metadata header
    - Tab 1: Pages (list of pages + text)
    - Tab 2: Figures (list of extracted images + captions)
"""

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from repositories.reference_repository import (
    ReferencePageRepository,
    ReferenceRepository,
    ReferenceImageRepository,
)


class ReferenceViewer(QWidget):
    """Show one reference: metadata, pages, and figures."""

    def __init__(self, session, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self.session = session
        self.ref_repo = ReferenceRepository(session)
        self.page_repo = ReferencePageRepository(session)
        self.img_repo = ReferenceImageRepository(session)

        self._current_ref_id: Optional[int] = None

        self._build_ui()

    # =====================================================
    # UI
    # =====================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # Header
        self.header_label = QLabel("No reference selected.")
        self.header_label.setWordWrap(True)
        self.header_label.setTextFormat(Qt.TextFormat.RichText)
        self.header_label.setStyleSheet(
            "background: #F3F6FA; padding: 10px; "
            "border-radius: 4px; font-size: 10pt;"
        )
        self.header_label.setMinimumHeight(80)
        root.addWidget(self.header_label)

        # Tabs
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._build_pages_tab()
        self._build_figures_tab()

    def _build_pages_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("<b>Pages</b>"))
        self.page_list = QListWidget()
        self.page_list.setMaximumWidth(220)
        left_layout.addWidget(self.page_list, 1)
        splitter.addWidget(left)

        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        splitter.addWidget(self.text_view)
        splitter.setSizes([220, 700])

        layout.addWidget(splitter)
        self.tabs.addTab(tab, "Pages")

        self.page_list.currentItemChanged.connect(self._on_page_selected)

    def _build_figures_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("<b>Figures</b>"))
        self.figure_list = QListWidget()
        self.figure_list.setMaximumWidth(220)
        left_layout.addWidget(self.figure_list, 1)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        self.figure_image = QLabel("Select a figure")
        self.figure_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.figure_image.setMinimumSize(400, 300)
        self.figure_image.setStyleSheet("background: #202936; color: white;")
        right_layout.addWidget(self.figure_image, 1)

        right_layout.addWidget(QLabel("Caption / Annotation:"))
        self.figure_caption = QPlainTextEdit()
        self.figure_caption.setMaximumHeight(80)
        self.figure_caption.setPlaceholderText("No caption extracted.")
        self.figure_caption.setReadOnly(True)
        right_layout.addWidget(self.figure_caption)

        splitter.addWidget(right)
        splitter.setSizes([220, 700])

        layout.addWidget(splitter)
        self.tabs.addTab(tab, "Figures")

        self.figure_list.currentItemChanged.connect(self._on_figure_selected)

    # =====================================================
    # Public API
    # =====================================================

    def set_reference(self, ref_id: Optional[int]):
        if ref_id is None:
            self.clear()
            return

        ref = self.ref_repo.get_by_id(ref_id)
        if ref is None:
            self.clear()
            return

        self._current_ref_id = ref.id
        self._render_header(ref)
        self._load_pages(ref.id, ref.language)
        self._load_figures(ref.id)

    def clear(self):
        self._current_ref_id = None
        self.header_label.setText("No reference selected.")
        
        self.page_list.blockSignals(True)
        self.page_list.clear()
        self.page_list.blockSignals(False)
        self.text_view.clear()
        
        self.figure_list.blockSignals(True)
        self.figure_list.clear()
        self.figure_list.blockSignals(False)
        self.figure_image.clear()
        self.figure_image.setText("Select a figure")
        self.figure_caption.clear()

    # =====================================================
    # Internals
    # =====================================================

    def _render_header(self, ref):
        # 1. Title and Ref Code
        lines = [f"<b>{ref.ref_code}</b> &mdash; <span style='font-size:11pt'>{ref.title}</span>"]
        
        # 2. Meta Line (Authors, Year, Type, Language, Pages)
        meta = []
        if ref.authors: meta.append(f"<b>Authors:</b> {ref.authors}")
        if ref.year: meta.append(f"<b>Year:</b> {ref.year}")
        meta.append(f"<b>Type:</b> {ref.source_type}")
        meta.append(f"<b>Language:</b> {ref.language}")
        if ref.page_count: meta.append(f"<b>Pages:</b> {ref.page_count}")
        if meta: lines.append(" &nbsp;·&nbsp; ".join(meta))

        # 3. Publication Details based on Reference Type
        pub_details = []
        stype = (ref.source_type or "Book").lower()
        
        if "paper" in stype:
            if getattr(ref, 'journal_name', None): pub_details.append(f"<i>{ref.journal_name}</i>")
            if getattr(ref, 'volume', None): pub_details.append(f"Vol. {ref.volume}")
            if getattr(ref, 'issue', None): pub_details.append(f"Issue {ref.issue}")
            if getattr(ref, 'page_range', None): pub_details.append(f"pp. {ref.page_range}")
            if getattr(ref, 'issn', None): pub_details.append(f"ISSN: {ref.issn}")
            
        elif "website" in stype or "webpage" in stype:
            if getattr(ref, 'publisher', None): pub_details.append(f"<i>{ref.publisher}</i>")
            if getattr(ref, 'access_date', None): pub_details.append(f"Accessed: {ref.access_date}")
            
        else: # Default to Book
            if getattr(ref, 'publisher', None): pub_details.append(f"Publisher: {ref.publisher}")
            if getattr(ref, 'edition', None): pub_details.append(f"Edition: {ref.edition}")
            if getattr(ref, 'isbn', None): pub_details.append(f"ISBN: {ref.isbn}")
            
        if pub_details:
            lines.append(" &nbsp;·&nbsp; ".join(pub_details))

        # 4. Links (DOI and URL)
        links = []
        if getattr(ref, 'doi', None):
            links.append(f"<b>DOI:</b> <a href='https://doi.org/{ref.doi}' style='color:#1976D2;'>https://doi.org/{ref.doi}</a>")
        if getattr(ref, 'url', None):
            links.append(f"<b>URL:</b> <a href='{ref.url}' style='color:#1976D2;'>{ref.url}</a>")
        if links:
            lines.append("<br>".join(links))

        # 5. Notes and Verification Flag
        if ref.notes:
            notes = ref.notes.replace("<", "&lt;").replace(">", "&gt;")
            lines.append(f"<i>Notes: {notes}</i>")
            
        if not getattr(ref, "metadata_verified", False):
            lines.append("<span style='color:#D32F2F; font-weight:bold; font-size:9pt;'>⚠ Metadata not verified (missing mandatory fields)</span>")

        self.header_label.setText("<br>".join(lines))

    def _load_pages(self, ref_id: int, language: str):
        pages = self.page_repo.get_by_reference(ref_id)

        self.page_list.blockSignals(True)
        self.page_list.clear()

        for page in pages:
            if page.printed_page_number:
                label = f"PDF {page.pdf_page_index} (printed {page.printed_page_number})"
            else:
                label = f"Page {page.pdf_page_index}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, page.id)
            self.page_list.addItem(item)

        self.page_list.blockSignals(False)

        if language == "ar":
            self.text_view.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        else:
            self.text_view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)

        if self.page_list.count() > 0:
            self.page_list.setCurrentRow(0)
        else:
            self.text_view.setPlainText("(No pages extracted.)")

    def _load_figures(self, ref_id: int):
        imgs = self.img_repo.get_by_reference(ref_id)

        self.figure_list.blockSignals(True)
        self.figure_list.clear()

        for img in imgs:
            label = f"{img.figure_label} (p.{img.page_id or '?'})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, img.image_path)
            # Store the caption directly in the item to avoid a DB query later
            item.setData(Qt.ItemDataRole.UserRole + 1, img.caption_text or "(No caption extracted.)")
            self.figure_list.addItem(item)

        self.figure_list.blockSignals(False)

        if self.figure_list.count() > 0:
            self.figure_list.setCurrentRow(0)
        else:
            self.figure_image.clear()
            self.figure_image.setText("No figures extracted for this reference.")
            self.figure_caption.clear()

    def _on_page_selected(self, current, previous):
        if current is None:
            self.text_view.clear()
            return
        page_id = current.data(Qt.ItemDataRole.UserRole)
        page = self.page_repo.get_by_id(page_id)
        if page:
            self.text_view.setPlainText(page.text or "")

    def _on_figure_selected(self, current, previous):
        if current is None:
            self.figure_image.clear()
            self.figure_caption.clear()
            return
        
        img_path = current.data(Qt.ItemDataRole.UserRole)
        caption = current.data(Qt.ItemDataRole.UserRole + 1)
        
        pixmap = QPixmap(str(img_path))
        
        if pixmap.isNull():
            self.figure_image.setText(f"Cannot load image:\n{Path(img_path).name}")
            self.figure_caption.setPlainText("(Image file missing on disk.)")
        else:
            # Scale to fit the label while keeping aspect ratio
            scaled = pixmap.scaled(
                self.figure_image.size(), 
                Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation
            )
            self.figure_image.setPixmap(scaled)
            self.figure_caption.setPlainText(caption)


# =========================================================
# Standalone test entry point
# =========================================================

if __name__ == "__main__":
    from database.session import SessionLocal

    app = QApplication(sys.argv)
    session = SessionLocal()

    ref_repo = ReferenceRepository(session)
    refs = ref_repo.get_all()
    
    window = ReferenceViewer(session)
    if refs:
        window.set_reference(refs[0].id)
        window.setWindowTitle(f"Reference Viewer — {refs[0].ref_code}")
    else:
        window.setWindowTitle("Reference Viewer — no refs found")
        
    window.resize(950, 700)
    window.show()

    app.exec()
    session.close()