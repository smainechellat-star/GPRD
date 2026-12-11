"""About / Credits dialog for GPRD."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QFrame
from PySide6.QtGui import QPixmap

class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About GPRD")
        self.setMinimumWidth(550)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        # Title
        title = QLabel("GPRD - Geological Petrographic Reference Database")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1a3a52;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        version = QLabel("Version 0.1.0")
        version.setStyleSheet("color: #666; font-size: 12px;")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #E0E7EF; max-height: 1px;")
        layout.addWidget(line)

        # Author Info (Updated with DOI)
        author_info = QLabel(
            "<p style='font-size: 13px; line-height: 1.6;'>"
            "<b>Author:</b> Smaine Chellat<br>"
            "<b>ORCID:</b> <a href='https://orcid.org/0000-0003-4103-0436' style='color: #1565c0; text-decoration: none;'>0000-0003-4103-0436</a><br>"
            "<b>Affiliation:</b> University Constantine 1, Geological Department, Algeria<br>"
            "<b>Contact:</b> <a href='mailto:smaine.chellat@gmail.com, smaine.chellat@umc.edu.dz' style='color: #1565c0; text-decoration: none;'>smaine.chellat@gmail.com, smaine.chellat@umc.edu.dz</a><br>"
            "<b>DOI:</b> <a href='https://doi.org/10.5281/zenodo.24082919' style='color: #1565c0; text-decoration: none;'>10.5281/zenodo.24082919</a>"
            "</p>"
        )
        author_info.setOpenExternalLinks(True) # Makes links clickable
        layout.addWidget(author_info)

        # Description
        desc = QLabel(
            "<p style='color: #444; line-height: 1.4;'>"
            "A comprehensive desktop application for managing geological projects, analyzing "
            "petrographic images, classifying rock samples, interpreting depositional environments, "
            "and generating professional stratigraphic reports."
            "</p>"
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # License
        license_label = QLabel(
            "<p style='color: #666; font-size: 11px; margin-top: 10px;'>"
            "<b>License:</b> MIT License<br>"
            "Copyright (c) 2026 CHELLAT Smaine. All rights reserved."
            "</p>"
        )
        license_label.setWordWrap(True)
        layout.addWidget(license_label)

        # Close button
        btn_close = QPushButton("Close")
        btn_close.setMinimumHeight(35)
        btn_close.setStyleSheet("background-color: #E5ECF3; border: 1px solid #B8C5D3; border-radius: 5px;")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)