"""
GPRD - Reusable image viewer widget.

Displays one image with:
    - Zoom (mouse wheel)
    - Fit to window
    - Reset to 100%
    - Info caption (dimensions, magnification, calibration)
    - Interactive scale calibration
    - Export with scale bar burned in (native resolution)

It is a standalone widget. It does not talk to the database.
"""

import math
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
)


MIN_ZOOM = 0.1
MAX_ZOOM = 20.0
ZOOM_STEP = 1.15

# "Nice" scale-bar lengths in microns.
NICE_MICRONS = [
    1, 2, 5,
    10, 20, 50,
    100, 200, 500,
    1000, 2000, 5000,
    10000, 20000,
]

SCALE_BAR_TARGET_PX = 150  # preferred on-screen length of the bar


# =========================================================
# Image canvas (QLabel subclass with interactive line)
# =========================================================

class _ImageCanvas(QLabel):
    """QLabel that draws the calibration line during drag."""

    calibration_completed = Signal(float)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self._zoom: float = 1.0
        self._calibration_mode: bool = False
        self._drag_start = None
        self._drag_end = None
        self._pending_line = None

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setText("No image loaded.")
        self.setStyleSheet(
            "color: #6b7a8f; font-style: italic; padding: 40px;"
        )
        self.setMouseTracking(True)

    def set_zoom_factor(self, zoom: float):
        self._zoom = max(1e-6, float(zoom))
        self.update()

    def set_calibration_mode(self, enabled: bool):
        self._calibration_mode = bool(enabled)
        if enabled:
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.unsetCursor()
            self._drag_start = None
            self._drag_end = None
        self.update()

    def clear_all_overlays(self):
        self._pending_line = None
        self._drag_start = None
        self._drag_end = None
        self.update()

    def clear_pending_line(self):
        self._pending_line = None
        self._drag_start = None
        self._drag_end = None
        self.update()

    def mousePressEvent(self, event: QMouseEvent):
        if not self._calibration_mode:
            super().mousePressEvent(event)
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            self._drag_start = pos
            self._drag_end = pos
            self._pending_line = None
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if not self._calibration_mode or self._drag_start is None:
            super().mouseMoveEvent(event)
            return
        self._drag_end = event.position().toPoint()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if (
            not self._calibration_mode
            or self._drag_start is None
            or event.button() != Qt.MouseButton.LeftButton
        ):
            super().mouseReleaseEvent(event)
            return

        self._drag_end = event.position().toPoint()
        dx = self._drag_end.x() - self._drag_start.x()
        dy = self._drag_end.y() - self._drag_start.y()
        display_length = math.hypot(dx, dy)

        if display_length < 2.0:
            self._drag_start = None
            self._drag_end = None
            self.update()
            event.accept()
            return

        pixel_length = display_length / self._zoom
        self._pending_line = (self._drag_start, self._drag_end)
        self._drag_start = None
        self._drag_end = None
        self.update()

        self.calibration_completed.emit(float(pixel_length))
        event.accept()

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._pending_line is not None:
            p1, p2 = self._pending_line
            painter.setPen(QPen(QColor(255, 200, 0), 2))
            painter.drawLine(p1, p2)
            painter.setBrush(QColor(255, 200, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(p1, 4, 4)
            painter.drawEllipse(p2, 4, 4)

        if self._drag_start is not None and self._drag_end is not None:
            painter.setPen(QPen(QColor(255, 90, 90), 2, Qt.PenStyle.DashLine))
            painter.drawLine(self._drag_start, self._drag_end)

        painter.end()


# =========================================================
# Scale-bar overlay (fixed to viewport bottom-left)
# =========================================================

class _ScaleBarOverlay(QWidget):
    """Draws a real-world scale bar at the bottom-left of the viewport."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True
        )
        self._zoom: float = 1.0
        self._microns_per_pixel: Optional[float] = None

    def set_state(
        self,
        zoom: float,
        microns_per_pixel: Optional[float],
    ):
        self._zoom = max(1e-6, float(zoom))
        if microns_per_pixel is not None and microns_per_pixel <= 0:
            microns_per_pixel = None
        self._microns_per_pixel = microns_per_pixel
        self.update()

    def paintEvent(self, event):
        if not self._microns_per_pixel:
            return

        nice_microns, bar_px = self._pick_nice_scale()
        if not nice_microns or bar_px <= 0:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        margin = 15
        y = self.height() - margin - 12
        x0 = margin
        x1 = x0 + bar_px

        painter.setPen(QPen(QColor(255, 255, 255), 4))
        painter.drawLine(int(x0), int(y), int(x1), int(y))
        painter.drawLine(int(x0), int(y) - 6, int(x0), int(y) + 6)
        painter.drawLine(int(x1), int(y) - 6, int(x1), int(y) + 6)

        painter.setPen(QPen(QColor(0, 0, 0), 2))
        painter.drawLine(int(x0), int(y), int(x1), int(y))
        painter.drawLine(int(x0), int(y) - 6, int(x0), int(y) + 6)
        painter.drawLine(int(x1), int(y) - 6, int(x1), int(y) + 6)

        label = self._format_microns(nice_microns)
        text_x = int((x0 + x1) / 2 - 20)
        text_y = int(y - 10)

        painter.setPen(QColor(255, 255, 255))
        painter.drawText(text_x + 1, text_y + 1, label)
        painter.setPen(QColor(0, 0, 0))
        painter.drawText(text_x, text_y, label)
        painter.end()

    def _pick_nice_scale(self) -> tuple[int, float]:
        if not self._microns_per_pixel:
            return 0, 0.0
        target_microns = (
            SCALE_BAR_TARGET_PX * self._microns_per_pixel / self._zoom
        )
        nice = min(NICE_MICRONS, key=lambda v: abs(v - target_microns))
        bar_px = nice / self._microns_per_pixel * self._zoom
        return nice, bar_px

    @staticmethod
    def _format_microns(microns: int) -> str:
        if microns >= 1000:
            return f"{microns / 1000:g} mm"
        return f"{microns:g} µm"


# =========================================================
# Public viewer widget
# =========================================================

class ImageViewer(QWidget):
    """A scrollable, zoomable image display widget with calibration."""

    calibration_requested = Signal(float)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self._source_pixmap: Optional[QPixmap] = None
        self._zoom: float = 1.0
        self._image_path: Optional[Path] = None
        self._microns_per_pixel: Optional[float] = None
        self._caption_extra: Optional[str] = None

        self._build_ui()

    # --------------------------------------------------
    # UI
    # --------------------------------------------------

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(8, 4, 8, 4)
        toolbar.setSpacing(6)

        self.btn_fit = QPushButton("Fit")
        self.btn_reset = QPushButton("100%")
        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_out = QPushButton("−")

        for btn in (
            self.btn_fit,
            self.btn_reset,
            self.btn_zoom_out,
            self.btn_zoom_in,
        ):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(26)

        self.lbl_zoom = QLabel("100%")
        self.lbl_zoom.setMinimumWidth(60)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)

        toolbar.addWidget(self.btn_fit)
        toolbar.addWidget(self.btn_reset)
        toolbar.addSpacing(10)
        toolbar.addWidget(self.btn_zoom_out)
        toolbar.addWidget(self.lbl_zoom)
        toolbar.addWidget(self.btn_zoom_in)
        toolbar.addStretch()

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.image_label = _ImageCanvas()
        self.scroll.setWidget(self.image_label)

        self.scale_overlay = _ScaleBarOverlay(self.scroll.viewport())
        self.scale_overlay.setGeometry(self.scroll.viewport().rect())
        self.scale_overlay.raise_()
        self.scroll.viewport().installEventFilter(self)

        self.caption = QLabel("")
        self.caption.setStyleSheet(
            "color: #536273; font-size: 9pt; padding: 2px 8px;"
        )

        root.addLayout(toolbar)
        root.addWidget(self.scroll, 1)
        root.addWidget(self.caption)

        self.btn_fit.clicked.connect(self.fit_to_window)
        self.btn_reset.clicked.connect(self.reset_zoom)
        self.btn_zoom_in.clicked.connect(
            lambda: self.set_zoom(self._zoom * ZOOM_STEP)
        )
        self.btn_zoom_out.clicked.connect(
            lambda: self.set_zoom(self._zoom / ZOOM_STEP)
        )
        self.image_label.calibration_completed.connect(
            self.calibration_requested.emit
        )

    def eventFilter(self, obj, event):
        if (
            obj is self.scroll.viewport()
            and event.type() == QEvent.Type.Resize
        ):
            self.scale_overlay.setGeometry(self.scroll.viewport().rect())
            self.scale_overlay.raise_()
        return super().eventFilter(obj, event)

    # --------------------------------------------------
    # Public API
    # --------------------------------------------------

    def load_image(
        self,
        image_path: Path | str,
        caption_text: Optional[str] = None,
    ) -> bool:
        image_path = Path(image_path)

        if not image_path.exists():
            self.clear()
            self.caption.setText(f"File not found: {image_path}")
            return False

        pixmap = QPixmap(str(image_path))
        if pixmap.isNull():
            self.clear()
            self.caption.setText(
                f"Cannot decode image: {image_path.name}"
            )
            return False

        self._image_path = image_path
        self._source_pixmap = pixmap
        self._zoom = 1.0
        self._microns_per_pixel = None
        self._caption_extra = caption_text

        self.image_label.clear_all_overlays()
        self.scale_overlay.set_state(self._zoom, None)

        self._apply_pixmap()
        self._update_caption()
        return True

    def clear(self):
        self._source_pixmap = None
        self._image_path = None
        self._zoom = 1.0
        self._microns_per_pixel = None
        self._caption_extra = None

        self.image_label.clear_all_overlays()
        self.image_label.clear()
        self.image_label.setText("No image loaded.")
        self.lbl_zoom.setText("100%")
        self.caption.setText("")
        self.scale_overlay.set_state(1.0, None)

    def set_zoom(self, zoom: float):
        if self._source_pixmap is None:
            return
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, zoom))
        if abs(zoom - self._zoom) < 1e-6:
            return
        self._zoom = zoom
        self._apply_pixmap()

    def fit_to_window(self):
        if self._source_pixmap is None:
            return
        vp = self.scroll.viewport().size()
        if vp.width() <= 0 or vp.height() <= 0:
            return
        pw = self._source_pixmap.width()
        ph = self._source_pixmap.height()
        if pw == 0 or ph == 0:
            return
        self._zoom = min(vp.width() / pw, vp.height() / ph)
        self._apply_pixmap()

    def reset_zoom(self):
        if self._source_pixmap is None:
            return
        self._zoom = 1.0
        self._apply_pixmap()

    # ---------- calibration API ----------

    def set_calibration_mode(self, enabled: bool):
        self.image_label.set_calibration_mode(bool(enabled))

    def set_scale_calibration(
        self,
        microns_per_pixel: Optional[float],
    ):
        if microns_per_pixel is not None and microns_per_pixel <= 0:
            microns_per_pixel = None
        self._microns_per_pixel = microns_per_pixel
        self.scale_overlay.set_state(self._zoom, microns_per_pixel)
        self._update_caption()

    def clear_pending_line(self):
        self.image_label.clear_pending_line()

    # ---------- export API ----------

    def export_with_scale_bar(self, target_path: Path | str) -> bool:
        """
        Save the current image to `target_path` with the scale bar
        rendered into the image at its native resolution.

        Returns True on success.
        Refuses if there is no image or no calibration.
        """
        if self._source_pixmap is None or self._image_path is None:
            return False
        if not self._microns_per_pixel:
            return False

        # Reload from disk to guarantee native resolution.
        image = QImage(str(self._image_path))
        if image.isNull():
            return False

        w = image.width()
        h = image.height()

        # Choose a "nice" length for the bar on the exported image.
        target_bar_px = max(30, int(w * 0.15))
        target_microns = target_bar_px * self._microns_per_pixel
        nice = min(NICE_MICRONS, key=lambda v: abs(v - target_microns))
        bar_px = nice / self._microns_per_pixel

        # Layout margins scaled to image size.
        margin_x = max(8, int(w * 0.03))
        margin_bottom = max(10, int(h * 0.06))
        bar_y = h - margin_bottom
        bar_x0 = margin_x
        bar_x1 = bar_x0 + bar_px

        line_thickness = max(2, int(h * 0.005))
        tick_height = max(6, int(h * 0.02))
        font_size = max(10, int(h * 0.025))

        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing, True
        )

        # White outline (contrast on dark backgrounds)
        painter.setPen(
            QPen(QColor(255, 255, 255, 230), line_thickness * 2 + 2)
        )
        painter.drawLine(int(bar_x0), int(bar_y), int(bar_x1), int(bar_y))
        painter.drawLine(
            int(bar_x0), int(bar_y - tick_height),
            int(bar_x0), int(bar_y + tick_height),
        )
        painter.drawLine(
            int(bar_x1), int(bar_y - tick_height),
            int(bar_x1), int(bar_y + tick_height),
        )

        # Dark bar (contrast on light backgrounds)
        painter.setPen(QPen(QColor(0, 0, 0, 255), line_thickness))
        painter.drawLine(int(bar_x0), int(bar_y), int(bar_x1), int(bar_y))
        painter.drawLine(
            int(bar_x0), int(bar_y - tick_height),
            int(bar_x0), int(bar_y + tick_height),
        )
        painter.drawLine(
            int(bar_x1), int(bar_y - tick_height),
            int(bar_x1), int(bar_y + tick_height),
        )

        # Text label
        label = _ScaleBarOverlay._format_microns(nice)

        font = QFont()
        font.setPixelSize(font_size)
        font.setBold(True)
        painter.setFont(font)

        metrics = QFontMetrics(font)
        text_width = metrics.horizontalAdvance(label)
        text_height = metrics.height()

        text_x = int((bar_x0 + bar_x1) / 2 - text_width / 2)
        text_y = int(bar_y - tick_height - text_height * 0.25)

        painter.setPen(QColor(255, 255, 255, 255))
        painter.drawText(text_x - 1, text_y - 1, label)
        painter.drawText(text_x + 1, text_y + 1, label)
        painter.setPen(QColor(0, 0, 0, 255))
        painter.drawText(text_x, text_y, label)

        painter.end()

        # Save with the chosen format.
        target_path = Path(target_path)
        ext = target_path.suffix.lower()

        if ext in (".jpg", ".jpeg"):
            if image.hasAlphaChannel():
                image = image.convertToFormat(QImage.Format.Format_RGB888)
            return image.save(str(target_path), "JPEG", 95)
        if ext in (".tif", ".tiff"):
            return image.save(str(target_path), "TIFF")
        if ext in (".bmp",):
            return image.save(str(target_path), "BMP")
        return image.save(str(target_path), "PNG")

    # --------------------------------------------------
    # Internals
    # --------------------------------------------------

    def _apply_pixmap(self):
        if self._source_pixmap is None:
            return
        w = max(1, int(self._source_pixmap.width() * self._zoom))
        h = max(1, int(self._source_pixmap.height() * self._zoom))
        scaled = self._source_pixmap.scaled(
            w,
            h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)
        self.image_label.resize(scaled.size())
        self.image_label.set_zoom_factor(self._zoom)
        self.lbl_zoom.setText(f"{int(self._zoom * 100)}%")

        self.scale_overlay.set_state(
            self._zoom, self._microns_per_pixel
        )
        self.scale_overlay.setGeometry(self.scroll.viewport().rect())
        self.scale_overlay.raise_()

    def _update_caption(self):
        if self._source_pixmap is None:
            self.caption.setText("")
            return

        w = self._source_pixmap.width()
        h = self._source_pixmap.height()
        parts = [f"{self._image_path.name}", f"{w} × {h} px"]

        if self._microns_per_pixel:
            parts.append(f"{self._microns_per_pixel:.4g} µm/px")
        if self._caption_extra:
            parts.append(self._caption_extra)

        self.caption.setText("   ·   ".join(parts))

    def wheelEvent(self, event: QWheelEvent):
        if self._source_pixmap is None:
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta > 0:
            self.set_zoom(self._zoom * ZOOM_STEP)
        elif delta < 0:
            self.set_zoom(self._zoom / ZOOM_STEP)
        event.accept()