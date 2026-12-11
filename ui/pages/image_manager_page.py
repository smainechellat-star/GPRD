"""
GPRD - Image Manager page.

Adds to the previous version:
    - "Export Image with Scale Bar..." button (Step E2).
"""

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from database.models import Sample
from services.image_set_service import ImageSetService
from ui.pages.image_viewer import ImageViewer


IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)"

EXPORT_FILTER = (
    "PNG Image (*.png);;"
    "JPEG Image (*.jpg *.jpeg);;"
    "TIFF Image (*.tif *.tiff);;"
    "Bitmap (*.bmp)"
)

SOURCE_TYPES = [
    "Laboratory",
    "Textbook",
    "Scientific article",
    "Digital collection",
    "Other",
]


class _ScaleDialog(QDialog):
    """Ask for the real-world length of the drawn calibration line."""

    OPTIONS = [
        ("2 mm",   2000.0),
        ("1 mm",   1000.0),
        ("500 µm",  500.0),
        ("250 µm",  250.0),
        ("125 µm",  125.0),
    ]

    def __init__(self, pixel_length: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choose scale reference")
        self.setModal(True)
        self.result_microns: Optional[float] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        info = QLabel(
            f"Calibration line length: <b>{pixel_length:.1f} px</b>"
            "<br><br>What is the real length of the distance you drew?"
        )
        layout.addWidget(info)

        self._radios: list[tuple[QRadioButton, float]] = []
        for label, microns in self.OPTIONS:
            rb = QRadioButton(label)
            self._radios.append((rb, microns))
            layout.addWidget(rb)

        self._radios[2][0].setChecked(True)  # default 500 µm

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept(self):
        for rb, microns in self._radios:
            if rb.isChecked():
                self.result_microns = microns
                self.accept()
                return
        QMessageBox.warning(self, "No selection", "Please choose a value.")


class ImageManagerPage(QWidget):
    """Full page for managing petrographic image sets."""

    def __init__(self, session, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self.session = session
        self.service = ImageSetService(session)

        self._current_set_id: Optional[int] = None
        self._current_image_id: Optional[int] = None
        self._current_image_mpp: Optional[float] = None

        self._build_ui()
        self.refresh_data()

    # =====================================================
    # UI construction
    # =====================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(15, 15, 15, 15)
        root.setSpacing(10)

        toolbar = QHBoxLayout()

        self.btn_new = QPushButton("New Image Set (XPL required)")
        self.btn_add_xpl = QPushButton("Add XPL to Set")
        self.btn_add_ppl = QPushButton("Add PPL to Set")

        for btn in (self.btn_new, self.btn_add_xpl, self.btn_add_ppl):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(30)

        self.btn_delete_set = QPushButton("Delete Set")
        self.btn_delete_set.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete_set.setMinimumHeight(30)

        toolbar.addWidget(self.btn_new)
        toolbar.addWidget(self.btn_add_xpl)
        toolbar.addWidget(self.btn_add_ppl)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_delete_set)

        root.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("<b>Image Sets</b>"))
        self.set_list = QListWidget()
        left_layout.addWidget(self.set_list, 1)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.header_label = QLabel("Select an image set from the list.")
        self.header_label.setWordWrap(True)
        self.header_label.setStyleSheet(
            "background: #F3F6FA; padding: 10px; border-radius: 4px;"
        )
        right_layout.addWidget(self.header_label)

        sample_row = QHBoxLayout()
        sample_row.addWidget(QLabel("Linked sample:"))
        self.sample_combo = QComboBox()
        self.sample_combo.setMinimumWidth(260)
        sample_row.addWidget(self.sample_combo)
        self.btn_apply_link = QPushButton("Apply")
        self.btn_apply_link.setCursor(Qt.CursorShape.PointingHandCursor)
        sample_row.addWidget(self.btn_apply_link)
        sample_row.addStretch()
        right_layout.addLayout(sample_row)

        lists_row = QHBoxLayout()

        xpl_box = QGroupBox("XPL Images — mandatory")
        xpl_box_layout = QVBoxLayout(xpl_box)
        self.xpl_list = QListWidget()
        xpl_box_layout.addWidget(self.xpl_list)
        lists_row.addWidget(xpl_box)

        ppl_box = QGroupBox("PPL Images — optional")
        ppl_box_layout = QVBoxLayout(ppl_box)
        self.ppl_list = QListWidget()
        ppl_box_layout.addWidget(self.ppl_list)
        lists_row.addWidget(ppl_box)

        right_layout.addLayout(lists_row, 1)

        cal_row = QHBoxLayout()
        cal_row.setSpacing(8)

        self.btn_calibrate = QPushButton("Calibrate Scale")
        self.btn_clear_cal = QPushButton("Clear Calibration")
        self.btn_export = QPushButton("Export Image with Scale Bar…")

        for b in (self.btn_calibrate, self.btn_clear_cal, self.btn_export):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(28)

        self.calibration_status_label = QLabel("No image selected")
        self.calibration_status_label.setStyleSheet(
            "color: #444; padding-left: 10px; font-size: 9pt;"
        )

        cal_row.addWidget(self.btn_calibrate)
        cal_row.addWidget(self.btn_clear_cal)
        cal_row.addWidget(self.btn_export)
        cal_row.addWidget(self.calibration_status_label)
        cal_row.addStretch()

        right_layout.addLayout(cal_row)

        self.viewer = ImageViewer()
        self.viewer.setMinimumHeight(280)
        right_layout.addWidget(self.viewer, 2)

        splitter.addWidget(right)
        splitter.setSizes([260, 940])

        root.addWidget(splitter, 1)

        self.btn_new.clicked.connect(self._on_new_set)
        self.btn_add_xpl.clicked.connect(self._on_add_xpl)
        self.btn_add_ppl.clicked.connect(self._on_add_ppl)
        self.btn_delete_set.clicked.connect(self._on_delete_set)
        self.btn_apply_link.clicked.connect(self._on_apply_link)
        self.btn_calibrate.clicked.connect(self._on_calibrate_clicked)
        self.btn_clear_cal.clicked.connect(self._on_clear_calibration_clicked)
        self.btn_export.clicked.connect(self._on_export_clicked)

        self.sample_combo.currentIndexChanged.connect(
            self._update_sample_combo_tooltip
        )
        self.set_list.currentItemChanged.connect(self._on_set_selected)
        self.xpl_list.currentItemChanged.connect(
            lambda cur, prev: self._on_image_selected(cur, "XPL")
        )
        self.ppl_list.currentItemChanged.connect(
            lambda cur, prev: self._on_image_selected(cur, "PPL")
        )
        self.viewer.calibration_requested.connect(
            self._on_calibration_requested
        )

        self._update_button_states()
        self._update_calibration_ui_state()

    # =====================================================
    # Public API
    # =====================================================

    def refresh_data(self):
        previous_id = self._current_set_id

        self.session.expire_all()
        self.set_list.blockSignals(True)
        self.set_list.clear()

        try:
            image_sets = self.service.image_set_repo.get_all()
            for s in image_sets:
                label = (
                    f"{s.image_set_code}   —   "
                    f"{s.source_type or 'no source'}"
                )
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, s.id)
                self.set_list.addItem(item)
        finally:
            self.set_list.blockSignals(False)

        if previous_id is not None and self._reselect_by_id(previous_id):
            pass
        elif self.set_list.count() > 0:
            self.set_list.setCurrentRow(0)
        else:
            self._current_set_id = None
            self._clear_details()

        self._update_button_states()
        self._update_calibration_ui_state()

    # =====================================================
    # Selection handlers
    # =====================================================

    def _on_set_selected(self, current, previous):
        if current is None:
            self._current_set_id = None
            self._clear_details()
            self._update_button_states()
            return

        set_id = current.data(Qt.ItemDataRole.UserRole)
        self._current_set_id = set_id
        self._load_set_details(set_id)
        self._update_button_states()

    def _on_image_selected(self, item, list_type: str):
        if item is None:
            return

        image_id = item.data(Qt.ItemDataRole.UserRole)
        if image_id is None:
            return

        img = self.service.image_repo.get_by_id(image_id)
        if img is None:
            return

        self._current_image_id = img.id
        self._current_image_mpp = img.microns_per_pixel

        self.viewer.load_image(img.image_path, caption_text=list_type)
        self.viewer.set_scale_calibration(img.microns_per_pixel)

        self._update_calibration_status_label()
        self._update_calibration_ui_state()

    # =====================================================
    # Details loader
    # =====================================================

    def _load_set_details(self, set_id: int):

        image_set = self.service.image_set_repo.get_by_id(set_id)
        if image_set is None:
            self._clear_details()
            return

        if image_set.sample_id is None:
            sample_line = "Sample: (none — direct submission)"
        else:
            sample_line = f"Sample ID: {image_set.sample_id}"

        self.header_label.setText(
            f"<b>{image_set.image_set_code}</b><br>"
            f"{sample_line}<br>"
            f"Source type: {image_set.source_type or '—'}<br>"
            f"Reference: {image_set.reference or '—'}"
        )

        self.xpl_list.blockSignals(True)
        self.xpl_list.clear()
        for img in self.service.image_repo.get_by_set_and_polarization(
            set_id, "XPL"
        ):
            name = img.original_filename or Path(img.image_path).name
            item = QListWidgetItem(
                f"{name}   [{img.width or '?'}×{img.height or '?'}]"
            )
            item.setData(Qt.ItemDataRole.UserRole, img.id)
            self.xpl_list.addItem(item)
        self.xpl_list.blockSignals(False)

        self.ppl_list.blockSignals(True)
        self.ppl_list.clear()
        for img in self.service.image_repo.get_by_set_and_polarization(
            set_id, "PPL"
        ):
            name = img.original_filename or Path(img.image_path).name
            item = QListWidgetItem(
                f"{name}   [{img.width or '?'}×{img.height or '?'}]"
            )
            item.setData(Qt.ItemDataRole.UserRole, img.id)
            self.ppl_list.addItem(item)
        self.ppl_list.blockSignals(False)

        self._reload_sample_combo(image_set.sample_id)
        self.viewer.clear()

        self._current_image_id = None
        self._current_image_mpp = None
        self._update_calibration_status_label()
        self._update_calibration_ui_state()

    def _clear_details(self):
        self.header_label.setText("Select an image set from the list.")

        self.xpl_list.blockSignals(True)
        self.xpl_list.clear()
        self.xpl_list.blockSignals(False)

        self.ppl_list.blockSignals(True)
        self.ppl_list.clear()
        self.ppl_list.blockSignals(False)

        self._reload_sample_combo(None)
        self.viewer.clear()

        self._current_image_id = None
        self._current_image_mpp = None
        self._update_calibration_status_label()
        self._update_calibration_ui_state()

    def _reload_sample_combo(self, current_sample_id: Optional[int]):
        self.sample_combo.blockSignals(True)
        self.sample_combo.clear()

        self.sample_combo.addItem(
            "(no sample — direct submission)", None
        )
        self.sample_combo.setItemData(
            0,
            "This image set is not linked to any registered sample.",
            Qt.ItemDataRole.ToolTipRole,
        )

        samples = (
            self.session.query(Sample)
            .order_by(Sample.sample_code)
            .all()
        )
        for s in samples:
            label = f"{s.sample_code}  (project {s.project_id})"
            tooltip = self._build_sample_tooltip(s)
            self.sample_combo.addItem(label, s.id)
            index = self.sample_combo.count() - 1
            self.sample_combo.setItemData(
                index, tooltip, Qt.ItemDataRole.ToolTipRole
            )

        for i in range(self.sample_combo.count()):
            if self.sample_combo.itemData(i) == current_sample_id:
                self.sample_combo.setCurrentIndex(i)
                break

        self.sample_combo.blockSignals(False)
        self._update_sample_combo_tooltip()

    @staticmethod
    def _build_sample_tooltip(sample: Sample) -> str:
        parts = [f"Sample: {sample.sample_code}"]
        if sample.locality:
            parts.append(f"Locality: {sample.locality}")
        if sample.formation:
            parts.append(f"Formation: {sample.formation}")
        if sample.lithology:
            parts.append(f"Lithology: {sample.lithology}")
        if sample.rock_type:
            parts.append(f"Rock type: {sample.rock_type}")
        if sample.geological_age:
            parts.append(f"Age: {sample.geological_age}")
        if sample.collector:
            parts.append(f"Collector: {sample.collector}")
        return "\n".join(parts)

    def _update_sample_combo_tooltip(self, *_args):
        tip = self.sample_combo.currentData(Qt.ItemDataRole.ToolTipRole)
        self.sample_combo.setToolTip(str(tip) if tip else "")

    def _reselect_by_id(self, set_id: int) -> bool:
        for i in range(self.set_list.count()):
            item = self.set_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == set_id:
                self.set_list.setCurrentItem(item)
                return True
        return False

    def _update_button_states(self):
        has = self._current_set_id is not None
        self.btn_add_xpl.setEnabled(has)
        self.btn_add_ppl.setEnabled(has)
        self.btn_delete_set.setEnabled(has)
        self.btn_apply_link.setEnabled(has)

    def _update_calibration_ui_state(self):
        has_image = self._current_image_id is not None
        is_calibrated = self._current_image_mpp is not None
        self.btn_calibrate.setEnabled(has_image)
        self.btn_clear_cal.setEnabled(has_image and is_calibrated)
        self.btn_export.setEnabled(has_image and is_calibrated)

    def _update_calibration_status_label(self):
        if self._current_image_id is None:
            self.calibration_status_label.setText("No image selected")
            return
        if self._current_image_mpp is None:
            self.calibration_status_label.setText(
                "Not calibrated — click 'Calibrate Scale'"
            )
            return
        self.calibration_status_label.setText(
            f"Calibrated: {self._current_image_mpp:.4g} µm/px"
        )

    # =====================================================
    # Calibration actions
    # =====================================================

    def _on_calibrate_clicked(self):
        if self._current_image_id is None:
            QMessageBox.information(
                self, "No image selected",
                "Select an XPL or PPL image first."
            )
            return

        if self._current_image_mpp is not None:
            reply = QMessageBox.question(
                self, "Recalibrate?",
                f"This image is already calibrated at "
                f"{self._current_image_mpp:.4g} µm/px.\n"
                f"Do you want to replace that calibration?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.viewer.clear_pending_line()
        self.viewer.set_calibration_mode(True)
        self.calibration_status_label.setText(
            "Drag a line over a known distance (e.g. the printed scale bar)…"
        )

    def _on_calibration_requested(self, pixel_length: float):
        self.viewer.set_calibration_mode(False)

        if self._current_image_id is None:
            self.viewer.clear_pending_line()
            self._update_calibration_status_label()
            return

        dlg = _ScaleDialog(pixel_length, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self.viewer.clear_pending_line()
            self._update_calibration_status_label()
            return

        chosen_microns = dlg.result_microns
        if chosen_microns is None:
            self.viewer.clear_pending_line()
            self._update_calibration_status_label()
            return

        mpp = chosen_microns / pixel_length

        try:
            self.service.set_image_calibration(
                image_id=self._current_image_id,
                microns_per_pixel=mpp,
                calibration_reference_px=pixel_length,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Calibration error", str(exc))
            self.viewer.clear_pending_line()
            self._update_calibration_status_label()
            return

        self.viewer.clear_pending_line()
        self.viewer.set_scale_calibration(mpp)
        self._current_image_mpp = mpp
        self._update_calibration_status_label()
        self._update_calibration_ui_state()

    def _on_clear_calibration_clicked(self):
        if self._current_image_id is None or self._current_image_mpp is None:
            return

        reply = QMessageBox.question(
            self, "Clear calibration?",
            "Remove the scale calibration from this image?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.service.clear_image_calibration(self._current_image_id)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return

        self._current_image_mpp = None
        self.viewer.set_scale_calibration(None)
        self.viewer.clear_pending_line()
        self._update_calibration_status_label()
        self._update_calibration_ui_state()

    # =====================================================
    # Export action
    # =====================================================

    def _on_export_clicked(self):
        if self._current_image_id is None:
            QMessageBox.information(
                self, "No image selected",
                "Select an XPL or PPL image first.",
            )
            return
        if self._current_image_mpp is None:
            QMessageBox.information(
                self, "Not calibrated",
                "Calibrate the scale before exporting with a scale bar.",
            )
            return

        img = self.service.image_repo.get_by_id(self._current_image_id)
        if img is None:
            QMessageBox.critical(self, "Error", "Image not found.")
            return

        source = Path(img.image_path)
        suggested = source.with_name(
            f"{source.stem}_with_scalebar.png"
        )

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export image with scale bar",
            str(suggested),
            EXPORT_FILTER,
        )
        if not path:
            return

        try:
            ok = self.viewer.export_with_scale_bar(path)
        except Exception as exc:
            QMessageBox.critical(self, "Export error", str(exc))
            return

        if not ok:
            QMessageBox.warning(
                self, "Export failed",
                "The image could not be exported. "
                "Make sure the image is calibrated.",
            )
            return

        QMessageBox.information(
            self, "Exported",
            f"Saved to:\n{path}",
        )

    # =====================================================
    # Other actions
    # =====================================================

    def _on_new_set(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select XPL image (required)",
            "",
            IMAGE_FILTER,
        )
        if not path:
            return

        source_type, ok = QInputDialog.getItem(
            self,
            "Image Source",
            "Source type (optional):",
            SOURCE_TYPES,
            0,
            False,
        )
        if not ok:
            source_type = None

        try:
            image_set = self.service.create_image_set_with_xpl(
                path,
                source_type=source_type,
            )
            QMessageBox.information(
                self, "Created",
                f"Image set created: {image_set.image_set_code}",
            )
            self._current_set_id = image_set.id
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_add_xpl(self):
        if self._current_set_id is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Select additional XPL image", "", IMAGE_FILTER
        )
        if not path:
            return
        try:
            self.service.add_xpl_image(self._current_set_id, path)
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_add_ppl(self):
        if self._current_set_id is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Select PPL image (optional)", "", IMAGE_FILTER
        )
        if not path:
            return
        try:
            self.service.add_ppl_image(self._current_set_id, path)
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_apply_link(self):
        if self._current_set_id is None:
            return
        sample_id = self.sample_combo.currentData()
        try:
            self.service.link_to_sample(self._current_set_id, sample_id)
            QMessageBox.information(self, "Updated", "Sample link updated.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_delete_set(self):
        if self._current_set_id is None:
            return
        reply = QMessageBox.question(
            self, "Delete image set",
            "Delete this image set and all its image files?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.service.delete_image_set(self._current_set_id)
            self._current_set_id = None
            self._current_image_id = None
            self._current_image_mpp = None
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))


# =========================================================
# Standalone test entry point
# =========================================================

if __name__ == "__main__":
    from database.session import SessionLocal

    app = QApplication(sys.argv)
    session = SessionLocal()

    window = ImageManagerPage(session)
    window.setWindowTitle("Image Manager — standalone test")
    window.resize(1250, 850)
    window.show()

    exit_code = app.exec()
    session.close()
    sys.exit(exit_code)