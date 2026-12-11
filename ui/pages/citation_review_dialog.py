"""Small PySide6 review dialog for extracted citations and bibliography entries.
Launch from the existing Reference Library page for a selected reference ID.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QPushButton,
    QLabel,QTableWidget,QTableWidgetItem,QMessageBox,QHeaderView)
from services.reference_service import ReferenceService

class CitationReviewDialog(QDialog):
    def __init__(self, session, reference_id: int, parent=None):
        super().__init__(parent); self.session=session; self.reference_id=reference_id
        self.service=ReferenceService(session); self.setWindowTitle("GPRD — Citation and bibliography extraction")
        self.resize(1050,650); root=QVBoxLayout(self)
        root.addWidget(QLabel("Extract author–year citations and bibliography entries from this imported document."))
        bar=QHBoxLayout(); self.run_btn=QPushButton("Extract / Re-extract citations"); self.refresh_btn=QPushButton("Refresh results")
        self.status=QLabel("Not yet extracted"); bar.addWidget(self.run_btn); bar.addWidget(self.refresh_btn); bar.addWidget(self.status,1); root.addLayout(bar)
        self.tabs=QComboBox(); self.tabs.addItems(["Detected in-text citations","Bibliography entries"]); root.addWidget(self.tabs)
        self.table=QTableWidget(0,5); self.table.setHorizontalHeaderLabels(["Authors / citation","Year","Title / context","Page","Status"]); self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch); root.addWidget(self.table)
        self.run_btn.clicked.connect(self.run_extraction); self.refresh_btn.clicked.connect(self.load_results); self.tabs.currentIndexChanged.connect(self.load_results)
        self.load_results()
    def run_extraction(self):
        try:
            result=self.service.extract_internal_citations(self.reference_id)
            self.status.setText(f"Bibliography: {result['bibliography_entries']} | In-text: {result['intext_citations']} | Matched: {result['matched']} | Unmatched: {result['unmatched']} | Ambiguous: {result['ambiguous']}")
            self.load_results()
        except Exception as exc: QMessageBox.critical(self,"Extraction failed",str(exc))
    def load_results(self):
        try: data=self.service.get_extracted_citations(self.reference_id)
        except Exception as exc: QMessageBox.warning(self,"Cannot load",str(exc)); return
        rows=[]
        if self.tabs.currentIndex()==0:
            for x in data["citations"]:
                rows.append((x.authors_text, x.years_json, x.context or x.raw_citation,
                    x.printed_page_number or f"PDF {x.pdf_page_index+1}",x.match_status))
        else:
            for x in data["bibliography"]:
                rows.append((x.authors or "",str(x.year or ""),x.title or x.raw_text,
                    f"PDF {x.source_pdf_page+1}" if x.source_pdf_page is not None else "",x.validation_status))
        self.table.setRowCount(len(rows))
        for r,row in enumerate(rows):
            for c,value in enumerate(row):
                item=QTableWidgetItem(str(value)); item.setFlags(item.flags() & ~Qt.ItemIsEditable); self.table.setItem(r,c,item)
