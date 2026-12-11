"""
GPRD - Global application stylesheet.

A light, high-contrast theme shared by the main window, pages, dialogs,
tables, input controls and message boxes.
"""

APP_STYLE = """
QMainWindow, QWidget {
    background-color: #F3F6FA;
    color: #243447;
    font-family: "Segoe UI";
    font-size: 10pt;
}

QFrame#Sidebar {
    background-color: #172B45;
    border: none;
}

QLabel#AppTitle {
    color: #FFFFFF;
    background: transparent;
    font-size: 22pt;
    font-weight: 700;
}

QLabel#AppSubtitle {
    color: #C4D1DF;
    background: transparent;
    font-size: 9pt;
}

QPushButton#NavigationButton {
    background-color: transparent;
    color: #D6E1EE;
    text-align: left;
    padding: 12px 16px;
    border: none;
    border-radius: 6px;
    font-size: 10pt;
}

QPushButton#NavigationButton:hover {
    background-color: #294462;
    color: #FFFFFF;
}

QPushButton#NavigationButton:checked {
    background-color: #2878B9;
    color: #FFFFFF;
    font-weight: 700;
}

QPushButton#NavigationButton:disabled {
    background-color: transparent;
    color: #8FA0B3;
}

QFrame#ContentHeader {
    background-color: #FFFFFF;
    border: none;
    border-bottom: 1px solid #DCE3EB;
}

QLabel#HeaderTitle {
    color: #172B45;
    background: transparent;
    font-size: 12pt;
    font-weight: 700;
}

QLabel#InstitutionLabel {
    color: #596B7F;
    background: transparent;
    font-size: 9pt;
}

QLabel#PageTitle {
    color: #172B45;
    background: transparent;
    font-size: 19pt;
    font-weight: 700;
}

QLabel#PageDescription {
    color: #596B7F;
    background: transparent;
    font-size: 9pt;
}

QFrame#StatCard {
    background-color: #FFFFFF;
    border: 1px solid #DCE3EB;
    border-radius: 10px;
}

QLabel#StatTitle {
    color: #596B7F;
    background: transparent;
    font-size: 10pt;
}

QLabel#StatValue {
    color: #172B45;
    background: transparent;
    font-size: 25pt;
    font-weight: 700;
}

QLabel#WelcomeTitle {
    color: #172B45;
    background: transparent;
    font-size: 17pt;
    font-weight: 700;
}

QLabel#BodyText {
    color: #596B7F;
    background: transparent;
    font-size: 10pt;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QSpinBox,
QDoubleSpinBox {
    background-color: #FFFFFF;
    color: #202B3C;
    border: 1px solid #B8C4D1;
    border-radius: 6px;
    padding: 7px 9px;
    selection-background-color: #2878C7;
    selection-color: #FFFFFF;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 2px solid #2878C7;
}

QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled {
    background-color: #EEF1F5;
    color: #7B8794;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #202B3C;
    border: 1px solid #B8C4D1;
    selection-background-color: #2878C7;
    selection-color: #FFFFFF;
}

QPushButton {
    background-color: #E8EEF5;
    color: #1E293B;
    border: 1px solid #C5D0DD;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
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

QTableWidget, QTableView {
    background-color: #FFFFFF;
    alternate-background-color: #F5F8FC;
    color: #243447;
    gridline-color: #DCE3EB;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    selection-background-color: #D8E9FA;
    selection-color: #172B45;
}

QTableWidget::item, QTableView::item {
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

QScrollBar:vertical {
    background: #EEF2F6;
    width: 12px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #B8C4D1;
    min-height: 25px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #8FA0B3;
}

QScrollBar:horizontal {
    background: #EEF2F6;
    height: 12px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background: #B8C4D1;
    min-width: 25px;
    border-radius: 5px;
}

QToolTip {
    background-color: #172B45;
    color: #FFFFFF;
    border: 1px solid #425B76;
    padding: 5px;
}

QMessageBox, QDialog {
    background-color: #F4F6F9;
    color: #202B3C;
}

QMessageBox QLabel, QDialog QLabel {
    background-color: transparent;
    color: #202B3C;
}

QMessageBox QPushButton, QDialog QPushButton {
    background-color: #E3EAF2;
    color: #202B3C;
    border: 1px solid #B8C4D1;
    border-radius: 5px;
    padding: 7px 15px;
    min-width: 75px;
}

QMessageBox QPushButton:hover, QDialog QPushButton:hover {
    background-color: #D2DFED;
}

QDialog QLineEdit, QDialog QTextEdit, QDialog QComboBox {
    background-color: #FFFFFF;
    color: #202B3C;
    border: 1px solid #B8C4D1;
    border-radius: 5px;
    padding: 7px;
}

QDialog QLineEdit:focus, QDialog QTextEdit:focus, QDialog QComboBox:focus {
    border: 2px solid #2878C7;
}
"""
