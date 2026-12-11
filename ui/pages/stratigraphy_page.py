"""GPRD Stratigraphic Analysis page — measured sections and trends."""
import random
import json
from types import SimpleNamespace

from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import (
    QPainter, QColor, QPen, QFont, QPainterPath, QPolygonF
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QDialog, QFormLayout, QDialogButtonBox, QTextEdit, QAbstractItemView,
    QSplitter, QTabWidget, QDoubleSpinBox, QScrollArea, QSlider, QSizePolicy,
    QFileDialog, QApplication, QSpinBox
)

from database.session import get_session
from database.models import (
    Sample, Project, MeasuredSection, SectionBed, SectionSample
)
from services.stratigraphic_service import StratigraphicService


def safe_float(val, default=0.0):
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

def safe_int(val, default=0):
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


# =========================================================================
# GEOLOGICAL PATTERN PAINTER
# =========================================================================
class GeologicalSymbolPainter:
    @staticmethod
    def draw_pattern(painter: QPainter, rect: QRectF, pattern_code: str, bg_color: QColor):
        painter.fillRect(rect, bg_color)
        painter.setPen(QPen(QColor("#333333"), 0.8))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        L, T, R, B = int(rect.left()), int(rect.top()), int(rect.right()), int(rect.bottom())

        if "sandstone" in pattern_code:
            step = 6
            for x in range(L, R, step):
                for y in range(T, B, step):
                    offset = (y // step) % 2 * (step // 2)
                    painter.drawPoint(x + offset, y)
        elif "limestone" in pattern_code or "dolostone" in pattern_code:
            step = 10
            for y in range(T, B, step):
                painter.drawLine(L, y, R, y)
            for i, y in enumerate(range(T, B, step)):
                offset = 0 if i % 2 == 0 else step // 2
                for x in range(L + offset, R, step):
                    painter.drawLine(x, y, x, y + step)
        elif "shale" in pattern_code or "mudstone" in pattern_code or "marl" in pattern_code:
            step = 6
            for y in range(T, B, step):
                x = L
                while x < R:
                    painter.drawLine(x, y, min(x + 4, R), y)
                    x += 8
        elif "conglomerate" in pattern_code or "breccia" in pattern_code:
            for _ in range(int(rect.width() * rect.height() / 120)):
                rx = random.randint(L, R)
                ry = random.randint(T, B)
                painter.drawEllipse(rx, ry, random.randint(2, 5), random.randint(2, 5))
        elif "coal" in pattern_code:
            painter.fillRect(rect, QColor("#222222"))
            painter.setPen(QPen(QColor("#555555"), 1))
            for y in range(T, B, 4):
                painter.drawLine(L, y, R, y)
        elif "evaporite" in pattern_code or "gypsum" in pattern_code or "anhydrite" in pattern_code:
            step = 10
            for x in range(L, R, step):
                for y in range(T, B, step):
                    painter.drawLine(x - 3, y, x + 3, y)
                    painter.drawLine(x, y - 3, x, y + 3)

        painter.setPen(QPen(QColor("#333333"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)

    @staticmethod
    def draw_contact(painter: QPainter, x1, y1, x2, y2, contact_type="solid"):
        if contact_type == "dashed":
            pen = QPen(QColor("#000"), 2, Qt.PenStyle.DashLine)
        elif contact_type == "wavy":
            pen = QPen(QColor("#000"), 1.5, Qt.PenStyle.SolidLine)
            path = QPainterPath(QPointF(x1, y1))
            width = x2 - x1
            segments = 10
            for i in range(1, segments + 1):
                dx = width / segments
                dy = 3 if i % 2 == 0 else -3
                path.quadTo(x1 + (dx * i) - (dx / 2), y1 + dy, x1 + (dx * i), y1)
            painter.setPen(pen)
            painter.drawPath(path)
            return
        else:
            pen = QPen(QColor("#000"), 1.5, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.drawLine(x1, y1, x2, y2)


# =========================================================================
# ZOOMABLE LOG CANVAS
# =========================================================================
class StratigraphicLogCanvas(QWidget):
    zoom_changed = Signal(float)

    def __init__(self):
        super().__init__()
        self.section = None
        self.beds = []
        self.samples = []
        self._bed_colors = {}
        self._bed_codes = {}
        
        self.age_offsets = {}
        self.dragging_age = None
        self.drag_start_pos = None
        self.drag_start_offset = (0, 0)

        self.zoom_factor = 1.0
        self.base_width = 1300
        self.base_height = 600

        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.panning = False
        self.last_mouse_pos = None
        self._age_blocks_rects = {} 

    def set_data(self, section, beds, samples, bed_colors, bed_codes, age_offsets=None):
        self.section = section
        self.beds = beds
        self.samples = samples
        self._bed_colors = bed_colors
        self._bed_codes = bed_codes
        if age_offsets:
            self.age_offsets = age_offsets
        else:
            self.age_offsets = {}
        self.update_size()
        self.update()

    def set_zoom(self, factor):
        self.zoom_factor = max(0.4, min(factor, 4.0))
        self.update_size()
        self.update()

    def update_size(self):
        if self.section and getattr(self.section, "thickness_m", None):
            calc_h = int(safe_float(self.section.thickness_m) * 20)
            self.base_height = max(500, min(2000, calc_h))
        else:
            self.base_height = 600

        width = self.base_width * self.zoom_factor
        height = self.base_height * self.zoom_factor
        self.setFixedSize(int(width), int(height))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_changed.emit(self.zoom_factor + 0.1)
        elif delta < 0:
            self.zoom_changed.emit(self.zoom_factor - 0.1)
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            mouse_x = event.pos().x() / self.zoom_factor
            mouse_y = event.pos().y() / self.zoom_factor
            
            for age, rect in self._age_blocks_rects.items():
                if rect.contains(mouse_x, mouse_y):
                    self.dragging_age = age
                    self.drag_start_pos = (mouse_x, mouse_y)
                    current_offset = self.age_offsets.get(age, (0, 0))
                    self.drag_start_offset = current_offset
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    return

            self.panning = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.last_mouse_pos = event.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging_age:
            mouse_x = event.pos().x() / self.zoom_factor
            mouse_y = event.pos().y() / self.zoom_factor
            dx = mouse_x - self.drag_start_pos[0]
            dy = mouse_y - self.drag_start_pos[1]
            
            new_offset = (self.drag_start_offset[0] + dx, self.drag_start_offset[1] + dy)
            self.age_offsets[self.dragging_age] = new_offset
            self.update()
            event.accept()
            return

        if self.panning and self.last_mouse_pos:
            delta = event.pos() - self.last_mouse_pos
            self.last_mouse_pos = event.pos()
            parent = self.parent()
            while parent and not isinstance(parent, QScrollArea):
                parent = parent.parent()
            if parent:
                parent.horizontalScrollBar().setValue(
                    parent.horizontalScrollBar().value() - delta.x()
                )
                parent.verticalScrollBar().setValue(
                    parent.verticalScrollBar().value() - delta.y()
                )
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.dragging_age:
                self.dragging_age = None
                self.setCursor(Qt.CursorShape.ArrowCursor)
                event.accept()
                return
            
            if self.panning:
                self.panning = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.last_mouse_pos = None
                event.accept()

    def _get_auto_sea_level(self, bed):
        if bed.sea_level_value is not None:
            return safe_float(bed.sea_level_value)
        code = self._bed_codes.get(bed.lithology_type_id, "other")
        if code in ("conglomerate", "breccia"):
            return 10.0
        if code in ("sandstone",):
            return 40.0
        if code in ("siltstone",):
            return 60.0
        if code in ("shale", "mudstone", "marl"):
            return 80.0
        if code in ("limestone", "dolostone"):
            return 90.0
        return 50.0

    def _get_age_blocks(self, virtual_beds):
        blocks = []
        if not virtual_beds:
            return blocks

        current_age = None
        block_start_vh = 0.0
        block_end_vh = 0.0

        for vb in virtual_beds:
            age = getattr(vb.bed, "geological_age", None)
            if not age:
                for ss in self.samples:
                    if ss.bed_id == vb.bed.id and ss.geological_age:
                        age = ss.geological_age
                        break
            
            if not age and getattr(self.section, "stratigraphic_age", None):
                age = self.section.stratigraphic_age

            if not age:
                age = "Unknown"

            if current_age is None:
                current_age = age
                block_start_vh = vb.v_base
                block_end_vh = vb.v_top
            elif age == current_age:
                block_end_vh = vb.v_top
            else:
                blocks.append((block_end_vh, block_start_vh, current_age))
                current_age = age
                block_start_vh = vb.v_base
                block_end_vh = vb.v_top

        if current_age is not None:
            blocks.append((block_end_vh, block_start_vh, current_age))

        return blocks

    def _get_bed_grain_size(self, bed):
        if not bed.lithology_type_id and not bed.lithology_free:
            return None
        code = self._bed_codes.get(bed.lithology_type_id, bed.lithology_free or "").lower()
        if "conglomerate" in code or "breccia" in code: return 8
        if "sandstone" in code or "sand" in code: return 4
        if "siltstone" in code or "silt" in code: return 1
        if "mudstone" in code or "shale" in code or "marl" in code: return 0
        if "limestone" in code or "dolostone" in code: return 2
        if "evaporite" in code or "gypsum" in code: return 3
        return 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#FFFFFF"))

        if not self.beds:
            p.setPen(QColor("#888"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Add beds to preview the log.")
            return

        p.scale(self.zoom_factor, self.zoom_factor)

        x_age = 10
        x_thick = 80
        x_litho = 140
        x_sl = 230
        x_seq = 320       
        x_seq_desc = 400  
        x_litho_desc = 600 

        col_age_w = 60
        col_thick_w = 50
        col_litho_w = 80
        col_sl_w = 80
        col_seq_w = 80
        col_seq_desc_w = 200
        col_litho_desc_w = 500

        top_margin = 50
        bottom_margin = 40

        # 1. Sort beds by display_order descending (oldest at bottom, youngest at top)
        sorted_beds = sorted(self.beds, key=lambda b: (safe_int(b.display_order), b.id), reverse=True)
        
        # 2. Calculate virtual heights cumulatively
        virtual_beds = []
        current_height = 0.0
        for bed in sorted_beds:
            thickness = max(0.1, safe_float(bed.top_height_m) - safe_float(bed.base_height_m))
            vb = SimpleNamespace(
                bed=bed,
                v_base=current_height,
                v_top=current_height + thickness,
                thickness=thickness
            )
            virtual_beds.append(vb)
            current_height += thickness
            
        total_thickness = current_height
        if total_thickness <= 0:
            total_thickness = 1.0

        usable = self.base_height - top_margin - bottom_margin
        scale = usable / total_thickness

        def y_for(v_h):
            return self.base_height - bottom_margin - v_h * scale

        # 3. Draw Headers
        p.setPen(QColor("#000"))
        p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
        p.drawText(int(x_age), 20, "Age")
        p.drawText(int(x_thick), 20, "Thick.")
        p.drawText(int(x_litho), 20, "Lithology")
        p.drawText(int(x_sl), 20, "Sea Level")
        p.drawText(int(x_seq), 20, "Seq.")
        p.drawText(int(x_seq_desc), 20, "Description")
        p.drawText(int(x_litho_desc), 20, "Lithology Description")

        p.setFont(QFont("Sans Serif", 7))
        p.drawText(int(x_sl), 35, "low")
        p.drawText(int(x_sl + col_sl_w) - 15, 35, "high")
        p.drawLine(int(x_sl) + 20, 28, int(x_sl) + col_sl_w - 15, 28)
        p.drawLine(int(x_sl) + col_sl_w - 15, 28, int(x_sl) + col_sl_w - 20, 25)
        p.drawLine(int(x_sl) + col_sl_w - 15, 28, int(x_sl) + col_sl_w - 20, 31)

        p.setPen(QPen(QColor("#999"), 1))
        p.drawLine(10, top_margin - 10, self.base_width - 10, top_margin - 10)

        # 4. Draw Age Blocks
        self._age_blocks_rects = {}
        age_blocks = self._get_age_blocks(virtual_beds)
        p.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
        
        for top_vh, base_vh, age in age_blocks:
            top_y = y_for(top_vh)
            base_y = y_for(base_vh)
            mid_y = (top_y + base_y) / 2
            
            p.setPen(QPen(QColor("#ccc"), 1, Qt.PenStyle.DashLine))
            if top_vh < total_thickness:
                p.drawLine(x_age, top_y, x_litho_desc + col_litho_desc_w, top_y)
            if base_vh > 0:
                p.drawLine(x_age, base_y, x_litho_desc + col_litho_desc_w, base_y)

            p.setPen(QPen(QColor("#333"), 1.5))
            p.drawLine(x_age + 55, top_y, x_age + 55, base_y)

            offset = self.age_offsets.get(age, (0, 0))
            text_cx = x_age + 30 + offset[0]
            text_cy = mid_y + offset[1]
            rect = QRectF(text_cx - 20, text_cy - 50, 40, 100)
            self._age_blocks_rects[age] = rect

            p.save()
            p.translate(text_cx, text_cy)
            p.rotate(-90)
            p.setPen(QColor("#000"))
            p.drawText(-100, -10, 200, 20, Qt.AlignmentFlag.AlignCenter, age)
            p.restore()

        # 5. Draw Lithology
        for vb in virtual_beds:
            bed = vb.bed
            base_y = y_for(vb.v_base)
            top_y = y_for(vb.v_top)
            h_px = max(1, int(base_y - top_y))
            bg_color = QColor(self._bed_colors.get(bed.lithology_type_id, "#D9D9D9"))
            pattern_code = self._bed_codes.get(bed.lithology_type_id, "other")

            bed_rect = QRectF(x_litho, top_y, col_litho_w, h_px)
            GeologicalSymbolPainter.draw_pattern(p, bed_rect, pattern_code, bg_color)

            contact = getattr(bed, "contact_type", "solid")
            GeologicalSymbolPainter.draw_contact(p, x_litho, top_y, x_litho + col_litho_w, top_y, contact)

            p.setPen(QColor("#000"))
            p.setFont(QFont("Sans Serif", 8))
            if h_px > 12:
                p.drawText(int(x_thick), int(top_y) + 12, f"{vb.thickness:.1f} m")

            desc = bed.notes or bed.lithology_free or ""
            if desc and h_px > 10:
                p.setFont(QFont("Sans Serif", 8))
                text_rect = QRectF(x_litho_desc, top_y + 2, col_litho_desc_w, h_px - 4)
                p.drawText(
                    text_rect,
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                    desc,
                )

        # 6. Draw Relative Sea Level Curve
        points = []
        if virtual_beds:
            first_vb = virtual_beds[0]
            sl_val = self._get_auto_sea_level(first_vb.bed)
            x_sl_px = x_sl + (sl_val / 100.0) * col_sl_w
            points.append((x_sl_px, y_for(first_vb.v_base)))

            for vb in virtual_beds:
                sl_val = self._get_auto_sea_level(vb.bed)
                x_sl_px = x_sl + (sl_val / 100.0) * col_sl_w
                points.append((x_sl_px, y_for(vb.v_top)))

        if points:
            path = QPainterPath()
            path.moveTo(points[0][0], points[0][1])
            for i in range(1, len(points)):
                p0 = points[i - 1]
                p1 = points[i]
                dy = (p1[1] - p0[1]) / 2.0
                path.cubicTo(p0[0], p0[1] + dy, p1[0], p1[1] - dy, p1[0], p1[1])

            p.setPen(QPen(QColor("#1565c0"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)

        p.setPen(QPen(QColor("#333"), 1))
        p.drawRect(x_sl, top_margin, col_sl_w, usable)

        # 7. Draw Sequence Triangles and Description
        has_manual_tracts = any(getattr(vb.bed, "systems_tract", None) is not None for vb in virtual_beds)
        trends_to_draw = []

        if has_manual_tracts:
            current_tract = None
            block = []
            for vb in virtual_beds:
                tract = getattr(vb.bed, "systems_tract", None)
                if tract != current_tract:
                    if current_tract and block:
                        trends_to_draw.append((current_tract, block))
                    current_tract = tract
                    block = []
                if tract:
                    block.append(vb)
            if current_tract and block:
                trends_to_draw.append((current_tract, block))
        else:
            gs = [self._get_bed_grain_size(vb.bed) for vb in virtual_beds]
            last_valid = 0
            for i in range(len(gs)):
                if gs[i] is None:
                    gs[i] = last_valid
                else:
                    last_valid = gs[i]
                    
            if len(gs) > 1:
                current_trend = None
                start_idx = 0
                for i in range(1, len(gs)):
                    delta = gs[i] - gs[i-1]
                    if delta > 0:
                        if current_trend != "regression":
                            if current_trend == "transgression":
                                trends_to_draw.append(("TST", virtual_beds[start_idx:i]))
                            current_trend = "regression"
                            start_idx = i - 1
                    elif delta < 0:
                        if current_trend != "transgression":
                            if current_trend == "regression":
                                trends_to_draw.append(("HST", virtual_beds[start_idx:i]))
                            current_trend = "transgression"
                            start_idx = i - 1
                
                if current_trend == "transgression":
                    trends_to_draw.append(("TST", virtual_beds[start_idx:]))
                elif current_trend == "regression":
                    trends_to_draw.append(("HST", virtual_beds[start_idx:]))

        for tract, vbs in trends_to_draw:
            base_y = y_for(vbs[0].v_base)
            top_y = y_for(vbs[-1].v_top)
            center_x = x_seq + (col_seq_w / 2.0)
            half_width = (col_seq_w / 2.0) - 5
            
            if tract == "TST":
                color = QColor("#2196F3") 
                desc_text = "Transgression"
                poly = QPolygonF([
                    QPointF(center_x - half_width, base_y),
                    QPointF(center_x + half_width, base_y),
                    QPointF(center_x, top_y)
                ])
            elif tract in ("HST", "RST", "FRST", "LST"):
                color = QColor("#F44336") 
                desc_text = "Regression"
                poly = QPolygonF([
                    QPointF(center_x - half_width, top_y),
                    QPointF(center_x + half_width, top_y),
                    QPointF(center_x, base_y)
                ])
            else:
                continue
                
            p.setPen(QPen(QColor("#333"), 1.5))
            p.setBrush(color)
            p.drawPolygon(poly)
            
            label_y = (top_y + base_y) / 2
            p.setPen(color)
            p.setFont(QFont("Sans Serif", 14, QFont.Weight.Bold))
            p.drawText(int(x_seq_desc), int(label_y) - 15, 300, 30, 
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, desc_text)

            p.setPen(QColor("#000"))
            p.setFont(QFont("Sans Serif", 8, QFont.Weight.Bold))
            p.drawText(int(x_seq), int((top_y + base_y) / 2), col_seq_w, 20, Qt.AlignmentFlag.AlignCenter, tract)

        # 8. Draw Sample Markers
        p.setBrush(QColor("#D32F2F"))
        p.setPen(QPen(QColor("#8B0000"), 1))
        p.setFont(QFont("Sans Serif", 8))
        
        for ss in self.samples:
            vb_match = next((vb for vb in virtual_beds if vb.bed.id == ss.bed_id), None)
            if vb_match:
                mid_vh = (vb_match.v_base + vb_match.v_top) / 2.0
                y = int(y_for(mid_vh))
                p.drawEllipse(int(x_litho) + col_litho_w // 2 - 4, y - 4, 8, 8)
                if ss.sample:
                    p.setPen(QColor("#333"))
                    p.drawText(int(x_litho) + col_litho_w + 5, y + 4, ss.sample.sample_code)
                    p.setPen(QPen(QColor("#8B0000"), 1))
                    p.setBrush(QColor("#D32F2F"))


# =========================================================================
# DIALOGS
# =========================================================================
class NewSectionDialog(QDialog):
    def __init__(self, projects, section_data=None, parent=None):
        super().__init__(parent)
        self.is_edit = section_data is not None
        self.setWindowTitle("Edit Measured Section" if self.is_edit else "New Measured Section")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.project_combo = QComboBox()
        self.project_combo.addItem("(No project)", None)
        for p in projects:
            self.project_combo.addItem(f"{p.project_code} — {p.name}", p.id)
        form.addRow("Project:", self.project_combo)

        self.name_edit = QLineEdit()
        form.addRow("Name *:", self.name_edit)

        self.code_edit = QLineEdit()
        if self.is_edit:
            self.code_edit.setReadOnly(True)
            self.code_edit.setStyleSheet("background: #EEF2F5; color: #666;")
        else:
            self.code_edit.setPlaceholderText("Auto (SEC-0001)")
        form.addRow("Section code:", self.code_edit)

        self.formation_edit = QLineEdit()
        form.addRow("Formation:", self.formation_edit)

        self.locality_edit = QLineEdit()
        form.addRow("Location:", self.locality_edit)

        self.age_edit = QLineEdit()
        form.addRow("Stratigraphic age:", self.age_edit)

        self.thickness_spin = QDoubleSpinBox()
        self.thickness_spin.setRange(0, 100000)
        self.thickness_spin.setDecimals(2)
        self.thickness_spin.setSuffix(" m")
        form.addRow("Total thickness:", self.thickness_spin)

        self.datum_edit = QLineEdit()
        form.addRow("Datum:", self.datum_edit)

        self.geologist_edit = QLineEdit()
        form.addRow("Geologist:", self.geologist_edit)

        self.notes_edit = QTextEdit()
        self.notes_edit.setMinimumHeight(70)
        form.addRow("Description:", self.notes_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.is_edit:
            self._load_values(section_data)

    def _load_values(self, d):
        idx = self.project_combo.findData(d.get("project_id"))
        if idx >= 0:
            self.project_combo.setCurrentIndex(idx)
        self.code_edit.setText(d.get("section_code") or "")
        self.name_edit.setText(d.get("name") or "")
        self.formation_edit.setText(d.get("formation") or "")
        self.locality_edit.setText(d.get("location_name") or "")
        self.age_edit.setText(d.get("stratigraphic_age") or "")
        if d.get("thickness_m"):
            self.thickness_spin.setValue(safe_float(d["thickness_m"]))
        self.datum_edit.setText(d.get("datum_description") or "")
        self.geologist_edit.setText(d.get("geologist") or "")
        self.notes_edit.setPlainText(d.get("description") or "")

    def _validate(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Missing name", "Section name is required.")
            return
        self.accept()

    def get_data(self):
        data = {
            "name": self.name_edit.text().strip(),
            "project_id": self.project_combo.currentData(),
            "formation": self.formation_edit.text().strip() or None,
            "location_name": self.locality_edit.text().strip() or None,
            "stratigraphic_age": self.age_edit.text().strip() or None,
            "thickness_m": self.thickness_spin.value() or None,
            "datum_description": self.datum_edit.text().strip() or None,
            "geologist": self.geologist_edit.text().strip() or None,
            "description": self.notes_edit.toPlainText().strip() or None,
        }
        if not self.is_edit:
            data["section_code"] = self.code_edit.text().strip() or None
        return data


class AddBedDialog(QDialog):
    def __init__(self, lithology_types, bed_data=None, suggested_base=0.0, parent=None):
        super().__init__(parent)
        self.is_edit = bed_data is not None
        self.setWindowTitle("Edit Bed" if self.is_edit else "Add Bed")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.base_spin = QDoubleSpinBox()
        self.base_spin.setRange(0, 100000)
        self.base_spin.setDecimals(2)
        self.base_spin.setSuffix(" m")
        form.addRow("Base height:", self.base_spin)

        self.top_spin = QDoubleSpinBox()
        self.top_spin.setRange(0, 100000)
        self.top_spin.setDecimals(2)
        self.top_spin.setSuffix(" m")
        form.addRow("Top height:", self.top_spin)

        self.litho_combo = QComboBox()
        self.litho_combo.addItem("(unspecified)", None)
        for lt in lithology_types:
            self.litho_combo.addItem(f"{lt.name}", lt.id)
        form.addRow("Lithology:", self.litho_combo)

        self.age_edit = QLineEdit()
        self.age_edit.setPlaceholderText("e.g., Eocene")
        form.addRow("Geological Age:", self.age_edit)

        self.contact_combo = QComboBox()
        self.contact_combo.addItem("Solid (Conformable)", "solid")
        self.contact_combo.addItem("Dashed (Unconformity)", "dashed")
        self.contact_combo.addItem("Wavy (Gradational)", "wavy")
        form.addRow("Upper Contact:", self.contact_combo)

        self.seq_combo = QComboBox()
        self.seq_combo.addItem("None (Auto-detect)", None)
        self.seq_combo.addItem("TST (Transgressive - Blue)", "TST")
        self.seq_combo.addItem("HST/RST (Highstand/Regressive - Red)", "HST")
        self.seq_combo.addItem("LST (Lowstand - Red)", "LST")
        form.addRow("Systems Tract:", self.seq_combo)

        self.sl_spin = QDoubleSpinBox()
        self.sl_spin.setRange(0, 100)
        self.sl_spin.setDecimals(1)
        self.sl_spin.setSpecialValueText("Auto (Based on Lithology)")
        form.addRow("Sea Level (0-100):", self.sl_spin)

        self.notes_edit = QLineEdit()
        form.addRow("Description:", self.notes_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.is_edit:
            self._load_values(bed_data)
        else:
            # Smart defaults for new beds
            self.base_spin.setValue(safe_float(suggested_base))
            self.top_spin.setValue(safe_float(suggested_base) + 1.0)

    def _load_values(self, d):
        if d.get("base_height_m") is not None:
            self.base_spin.setValue(safe_float(d["base_height_m"]))
        if d.get("top_height_m") is not None:
            self.top_spin.setValue(safe_float(d["top_height_m"]))
        idx = self.litho_combo.findData(d.get("lithology_type_id"))
        if idx >= 0:
            self.litho_combo.setCurrentIndex(idx)
        self.age_edit.setText(d.get("geological_age") or "")
        idx = self.contact_combo.findData(d.get("contact_type", "solid"))
        if idx >= 0:
            self.contact_combo.setCurrentIndex(idx)
        idx = self.seq_combo.findData(d.get("systems_tract"))
        if idx >= 0:
            self.seq_combo.setCurrentIndex(idx)
        if d.get("sea_level_value") is not None:
            self.sl_spin.setValue(safe_float(d["sea_level_value"]))
        self.notes_edit.setText(d.get("notes") or "")

    def _validate(self):
        if self.top_spin.value() < self.base_spin.value():
            QMessageBox.warning(self, "Invalid", "Top height must be ≥ base height.")
            return
        self.accept()

    def get_data(self):
        sl_val = self.sl_spin.value()
        return {
            "base_height_m": self.base_spin.value(),
            "top_height_m": self.top_spin.value(),
            "lithology_type_id": self.litho_combo.currentData(),
            "geological_age": self.age_edit.text().strip() or None,
            "contact_type": self.contact_combo.currentData(),
            "systems_tract": self.seq_combo.currentData(),
            "sea_level_value": sl_val if sl_val > 0 else None,
            "notes": self.notes_edit.text().strip() or None,
        }


class PlaceSampleDialog(QDialog):
    def __init__(self, samples, beds, placement_data=None, parent=None):
        super().__init__(parent)
        self.is_edit = placement_data is not None
        self.setWindowTitle("Edit Placed Sample" if self.is_edit else "Place Sample")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.sample_combo = QComboBox()
        for s in samples:
            self.sample_combo.addItem(
                f"{s.sample_code} — {s.lithology or 'no lithology'}", s.id
            )
        form.addRow("Sample:", self.sample_combo)

        self.bed_combo = QComboBox()
        for b in beds:
            self.bed_combo.addItem(
                f"Bed #{b.bed_number} ({b.base_height_m:.2f} - {b.top_height_m:.2f} m)", b.id
            )
        form.addRow("Placed in Bed:", self.bed_combo)

        self.order_spin = QSpinBox()
        self.order_spin.setRange(0, 9999)
        self.order_spin.setSpecialValueText("Auto (By Height)")
        form.addRow("Serie Order:", self.order_spin)

        self.age_edit = QLineEdit()
        self.age_edit.setPlaceholderText("e.g. Eocene")
        form.addRow("Geological Age:", self.age_edit)

        self.bed_combo.currentIndexChanged.connect(self._on_bed_changed)

        self.notes_edit = QLineEdit()
        form.addRow("Notes:", self.notes_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.is_edit:
            self._load_values(placement_data)
        else:
            self._on_bed_changed()

    def _on_bed_changed(self):
        if self.is_edit and self.age_edit.text():
            return
        bed_id = self.bed_combo.currentData()
        if bed_id:
            for b in self.parent()._current_beds:
                if b.id == bed_id and b.geological_age:
                    self.age_edit.setText(b.geological_age)
                    break

    def _load_values(self, d):
        idx = self.sample_combo.findData(d.get("sample_id"))
        if idx >= 0:
            self.sample_combo.setCurrentIndex(idx)
        
        idx = self.bed_combo.findData(d.get("bed_id"))
        if idx >= 0:
            self.bed_combo.setCurrentIndex(idx)
            
        if d.get("display_order"):
            self.order_spin.setValue(safe_int(d["display_order"]))
        self.age_edit.setText(d.get("geological_age") or "")
        self.notes_edit.setText(d.get("notes") or "")

    def get_data(self):
        order_val = self.order_spin.value()
        return {
            "sample_id": self.sample_combo.currentData(),
            "bed_id": self.bed_combo.currentData(),
            "display_order": order_val if order_val > 0 else None,
            "geological_age": self.age_edit.text().strip() or None,
            "notes": self.notes_edit.text().strip() or None,
        }


# =========================================================================
# MAIN PAGE
# =========================================================================
class StratigraphyPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._bed_colors = {}
        self._bed_codes = {}
        self._sections = []
        self._lithology_types = []
        self._current_section = None
        self._current_beds = []
        self._current_samples = []
        self._available_samples = []

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 22)
        root.setSpacing(12)

        title = QLabel("Stratigraphic Analysis")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Build measured sections, position samples stratigraphically, and analyse vertical trends."
        )
        subtitle.setObjectName("pageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        bar = QHBoxLayout()
        self.btn_new = QPushButton("+ New Section")
        self.btn_new.setObjectName("addButton")
        self.btn_new.clicked.connect(self._on_new_section)
        self.btn_edit = QPushButton("Edit Selected")
        self.btn_edit.clicked.connect(self._on_edit_section)
        self.btn_delete = QPushButton("Delete Selected")
        self.btn_delete.clicked.connect(self._on_delete_section)
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self.refresh_data)

        bar.addWidget(self.btn_new)
        bar.addWidget(self.btn_edit)
        bar.addWidget(self.btn_delete)
        bar.addWidget(self.btn_refresh)
        bar.addStretch()
        root.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = QWidget()
        left.setMaximumWidth(450)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.sections_table = QTableWidget(0, 5)
        self.sections_table.setHorizontalHeaderLabels(
            ["Code", "Name", "Formation", "Thickness", "Status"]
        )
        self.sections_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.sections_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.sections_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.sections_table.setAlternatingRowColors(True)
        self.sections_table.verticalHeader().setVisible(False)
        self.sections_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.sections_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.sections_table.itemSelectionChanged.connect(self._on_section_selected)
        self.sections_table.doubleClicked.connect(self._on_section_double_clicked)
        ll.addWidget(self.sections_table)
        split.addWidget(left)

        right = QWidget()
        right.setMinimumWidth(400)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.detail_label = QLabel("Select a section…")
        self.detail_label.setStyleSheet(
            "background: #EEF2F5; padding: 8px; font-weight: bold;"
        )
        rl.addWidget(self.detail_label)

        self.tabs = QTabWidget()
        self._build_info_tab()
        self._build_beds_tab()
        self._build_samples_tab()
        self._build_log_tab()
        rl.addWidget(self.tabs, 1)
        split.addWidget(right)
        
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 4)
        split.setSizes([250, 850]) 
        
        root.addWidget(split, 1)

        self._set_section_tools_enabled(False)
        self._apply_style()

    def _build_info_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setStyleSheet(
            "background: #FAFBFC; border: 1px solid #D8E0E8; padding: 10px;"
        )
        layout.addWidget(self.info_text, 1)
        self.tabs.addTab(w, "Section Info")

    def _build_beds_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        bar = QHBoxLayout()
        self.btn_add_bed = QPushButton("+ Add Bed")
        self.btn_add_bed.clicked.connect(self._on_add_bed)
        self.btn_edit_bed = QPushButton("Edit Bed")
        self.btn_edit_bed.clicked.connect(self._on_edit_bed)
        self.btn_del_bed = QPushButton("Delete Bed")
        self.btn_del_bed.clicked.connect(self._on_delete_bed)
        bar.addWidget(self.btn_add_bed)
        bar.addWidget(self.btn_edit_bed)
        bar.addWidget(self.btn_del_bed)
        bar.addStretch()
        layout.addLayout(bar)

        self.beds_table = QTableWidget(0, 11)
        self.beds_table.setHorizontalHeaderLabels(
            ["Serie Order", "#", "Base (m)", "Top (m)", "Lithology", "Age", "Contact",
             "Sys. Tract", "Sea Level", "Description", "Move"]
        )
        self.beds_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.beds_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.beds_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.beds_table.setAlternatingRowColors(True)
        self.beds_table.verticalHeader().setVisible(False)
        self.beds_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.beds_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.beds_table.horizontalHeader().setSectionResizeMode(10, QHeaderView.ResizeMode.ResizeToContents)
        self.beds_table.doubleClicked.connect(self._on_bed_double_clicked)
        layout.addWidget(self.beds_table, 1)
        self.tabs.addTab(w, "Beds")

    def _build_samples_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        bar = QHBoxLayout()
        self.btn_place_sample = QPushButton("+ Place Sample")
        self.btn_place_sample.clicked.connect(self._on_place_sample)
        self.btn_edit_sample = QPushButton("Edit")
        self.btn_edit_sample.clicked.connect(self._on_edit_sample)
        self.btn_remove_sample = QPushButton("Remove")
        self.btn_remove_sample.clicked.connect(self._on_remove_sample)

        bar.addWidget(self.btn_place_sample)
        bar.addWidget(self.btn_edit_sample)
        bar.addWidget(self.btn_remove_sample)
        bar.addStretch()
        layout.addLayout(bar)

        self.samples_table = QTableWidget(0, 8)
        self.samples_table.setHorizontalHeaderLabels(
            ["Serie Order", "Bed", "Sample", "Lithology", "Rock name", "Age", "Notes", "Move"]
        )
        self.samples_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.samples_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.samples_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.samples_table.setAlternatingRowColors(True)
        self.samples_table.verticalHeader().setVisible(False)
        self.samples_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.samples_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.samples_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self.samples_table.doubleClicked.connect(self._on_sample_double_clicked)
        layout.addWidget(self.samples_table, 1)
        self.tabs.addTab(w, "Samples")

    def _build_log_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        zoom_bar = QHBoxLayout()
        zoom_bar.addWidget(QLabel("Zoom:"))

        self.btn_zoom_out = QPushButton("-")
        self.btn_zoom_out.setFixedWidth(30)
        self.btn_zoom_out.clicked.connect(self._zoom_out)

        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(40, 300)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setFixedWidth(150)
        self.zoom_slider.valueChanged.connect(self._on_zoom_slider_changed)

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setFixedWidth(30)
        self.btn_zoom_in.clicked.connect(self._zoom_in)

        self.lbl_zoom = QLabel("100%")

        zoom_bar.addWidget(self.btn_zoom_out)
        zoom_bar.addWidget(self.zoom_slider)
        zoom_bar.addWidget(self.btn_zoom_in)
        zoom_bar.addWidget(self.lbl_zoom)
        zoom_bar.addStretch()
        
        self.btn_save_layout = QPushButton("💾 Save Layout")
        self.btn_save_layout.setStyleSheet("background-color: #E8F5E9; font-weight: bold;")
        self.btn_save_layout.clicked.connect(self._on_save_layout)
        zoom_bar.addWidget(self.btn_save_layout)

        self.btn_export = QPushButton("📸 Export Log")
        self.btn_export.setStyleSheet(
            "background-color: #E3F2FD; font-weight: bold;"
        )
        self.btn_export.clicked.connect(self._on_export_log)
        zoom_bar.addWidget(self.btn_export)

        zoom_bar.addWidget(QLabel("<i>(Drag Age text to move. Scroll wheel to zoom, drag blank area to pan)</i>"))
        layout.addLayout(zoom_bar)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(False)
        self.scroll_area.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
        )

        self.log_canvas = StratigraphicLogCanvas()
        self.log_canvas.zoom_changed.connect(self._on_canvas_zoom_signal)
        self.scroll_area.setWidget(self.log_canvas)

        layout.addWidget(self.scroll_area, 1)
        self.tabs.addTab(w, "Log Preview")

    def _zoom_in(self):
        self.zoom_slider.setValue(min(300, self.zoom_slider.value() + 10))

    def _zoom_out(self):
        self.zoom_slider.setValue(max(40, self.zoom_slider.value() - 10))

    def _on_zoom_slider_changed(self, value: int):
        self.lbl_zoom.setText(f"{value}%")
        self.log_canvas.set_zoom(value / 100.0)

    def _on_canvas_zoom_signal(self, factor: float):
        value = max(40, min(300, int(round(factor * 100))))
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(value)
        self.zoom_slider.blockSignals(False)
        self.lbl_zoom.setText(f"{value}%")
        self.log_canvas.set_zoom(value / 100.0)

    def _on_save_layout(self):
        if not self._current_section:
            return
        offsets_json = json.dumps(self.log_canvas.age_offsets)
        with get_session() as session:
            try:
                StratigraphicService(session).update_section(self._current_section.id, log_offsets=offsets_json)
                QMessageBox.information(self, "Saved", "Log layout saved successfully.")
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not save layout:\n{exc}")

    def _on_export_log(self):
        if not self.log_canvas.beds:
            QMessageBox.information(
                self, "Nothing to export", "There are no beds to export."
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Log Image", "stratigraphic_log.png",
            "PNG Image (*.png);;JPEG Image (*.jpg);;All Files (*)"
        )
        if not path:
            return
        try:
            pixmap = self.log_canvas.grab()
            if not pixmap.save(path):
                QMessageBox.warning(self, "Export failed", "Could not save the image.")
                return
            QMessageBox.information(self, "Exported", f"Log image saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def _set_section_tools_enabled(self, enabled: bool):
        for w in (
            self.btn_edit, self.btn_delete,
            self.btn_add_bed, self.btn_edit_bed, self.btn_del_bed,
            self.btn_place_sample, self.btn_edit_sample, self.btn_remove_sample,
            self.btn_save_layout
        ):
            w.setEnabled(enabled)

    def refresh_data(self):
        with get_session() as session:
            svc = StratigraphicService(session)
            sections = svc.list_sections()
            self._sections = [
                {
                    "id": s.id,
                    "section_code": s.section_code,
                    "name": s.name,
                    "formation": s.formation,
                    "thickness_m": safe_float(s.thickness_m) if s.thickness_m is not None else None,
                    "status": s.status,
                    "project_id": s.project_id,
                    "location_name": s.location_name,
                    "stratigraphic_age": s.stratigraphic_age,
                    "datum_description": s.datum_description,
                    "geologist": s.geologist,
                    "description": s.description,
                    "log_offsets": getattr(s, "log_offsets", None),
                }
                for s in sections
            ]
            lithos = svc.list_lithology_types()
            self._lithology_types = [
                SimpleNamespace(
                    id=lt.id, name=lt.name, code=lt.code,
                    color_hex=lt.color_hex or "#D9D9D9",
                )
                for lt in lithos
            ]
            self._bed_colors = {lt.id: lt.color_hex for lt in self._lithology_types}
            self._bed_codes = {lt.id: lt.code for lt in self._lithology_types}

        self.sections_table.blockSignals(True)
        self.sections_table.setRowCount(len(self._sections))
        for row, s in enumerate(self._sections):
            self.sections_table.setItem(row, 0, QTableWidgetItem(s["section_code"] or ""))
            self.sections_table.setItem(row, 1, QTableWidgetItem(s["name"] or ""))
            self.sections_table.setItem(row, 2, QTableWidgetItem(s["formation"] or ""))
            thick = f"{safe_float(s['thickness_m']):.2f} m" if s["thickness_m"] else ""
            self.sections_table.setItem(row, 3, QTableWidgetItem(thick))
            self.sections_table.setItem(row, 4, QTableWidgetItem(s["status"] or ""))
        self.sections_table.blockSignals(False)

        if self._sections:
            self.sections_table.selectRow(0)
            self._on_section_selected()
        else:
            self._clear_details()

    def _clear_details(self):
        self.detail_label.setText("Select a section…")
        self.info_text.clear()
        self.beds_table.setRowCount(0)
        self.samples_table.setRowCount(0)
        self.log_canvas.set_data(None, [], [], {}, {})
        self._set_section_tools_enabled(False)
        self._current_section = None
        self._current_beds = []
        self._current_samples = []
        self._available_samples = []

    def _current_section_dict(self):
        row = self.sections_table.currentRow()
        if row < 0 or row >= len(getattr(self, "_sections", [])):
            return None
        return self._sections[row]

    def _on_section_selected(self):
        if self._current_section_dict() is None:
            self._clear_details()
            return
        self._set_section_tools_enabled(True)
        self._load_section_details(self._current_section_dict()["id"])

    def _on_section_double_clicked(self, index):
        self._on_edit_section()

    def _load_section_details(self, section_id: int):
        with get_session() as session:
            svc = StratigraphicService(session)
            section = svc.get_section(section_id)
            if section is None:
                self._clear_details()
                return
            section_ns = SimpleNamespace(
                id=section.id,
                section_code=section.section_code,
                name=section.name,
                formation=section.formation,
                location_name=section.location_name,
                stratigraphic_age=section.stratigraphic_age,
                thickness_m=safe_float(section.thickness_m) if section.thickness_m is not None else None,
                geologist=section.geologist,
                description=section.description,
                datum_description=section.datum_description,
                log_offsets=section.log_offsets,
            )

            beds_ns = []
            for b in svc.list_beds(section_id):
                beds_ns.append(SimpleNamespace(
                    id=b.id,
                    bed_number=str(b.bed_number),
                    base_height_m=safe_float(b.base_height_m),
                    top_height_m=safe_float(b.top_height_m),
                    lithology_type_id=b.lithology_type_id,
                    lithology_free=b.lithology_free,
                    contact_type=getattr(b, "contact_type", "solid") or "solid",
                    systems_tract=getattr(b, "systems_tract", None),
                    sea_level_value=safe_float(b.sea_level_value) if getattr(b, "sea_level_value", None) is not None else None,
                    notes=b.notes,
                    geological_age=getattr(b, "geological_age", None),
                    display_order=safe_int(b.display_order) if getattr(b, "display_order", None) is not None else 0,
                ))

            samples_ns = []
            for ss in svc.list_section_samples(section_id):
                sample_ns = None
                if ss.sample is not None:
                    sample_ns = SimpleNamespace(
                        id=ss.sample.id,
                        sample_code=ss.sample.sample_code,
                        lithology=ss.sample.lithology,
                    )
                samples_ns.append(SimpleNamespace(
                    id=ss.id,
                    height_m=safe_float(ss.height_m) if ss.height_m is not None else None,
                    geological_age=ss.geological_age,
                    notes=ss.notes,
                    sample_id=ss.sample_id,
                    display_order=safe_int(ss.display_order) if getattr(ss, "display_order", None) is not None else 0,
                    bed_id=ss.bed_id,
                    sample=sample_ns,
                ))

            available_samples = [
                SimpleNamespace(
                    id=s.id, sample_code=s.sample_code,
                    lithology=s.lithology, geological_age=s.geological_age,
                )
                for s in session.query(Sample).all()
            ]

        self._current_section = section_ns
        self._current_beds = beds_ns
        self._current_samples = samples_ns
        self._available_samples = available_samples

        self.detail_label.setText(
            f"{section_ns.section_code} — {section_ns.name}"
            f"   ({section_ns.formation or 'no formation'})"
        )
        self._refresh_info(section_ns)
        self._refresh_beds_table()
        self._refresh_samples_table()
        self._refresh_log_canvas()

    def _refresh_info(self, s):
        thick = f"{safe_float(s.thickness_m):.2f} m" if s.thickness_m else "—"
        html = (
            f"<b>Code:</b> {s.section_code or '—'}<br>"
            f"<b>Name:</b> {s.name or '—'}<br>"
            f"<b>Formation:</b> {s.formation or '—'}<br>"
            f"<b>Location:</b> {s.location_name or '—'}<br>"
            f"<b>Stratigraphic age:</b> {s.stratigraphic_age or '—'}<br>"
            f"<b>Total thickness:</b> {thick}<br>"
            f"<b>Datum:</b> {s.datum_description or '—'}<br>"
            f"<b>Geologist:</b> {s.geologist or '—'}<br><br>"
            f"<b>Description:</b><br>{(s.description or '—').replace(chr(10), '<br>')}"
        )
        self.info_text.setHtml(html)

    def _refresh_beds_table(self):
        display_order_map = {}
        for i, b in enumerate(self._current_beds):
            display_order_map[b.id] = b.display_order if (b.display_order and b.display_order > 0) else i + 1

        self.beds_table.setRowCount(len(self._current_beds))
        for row, bed in enumerate(self._current_beds):
            litho_name = "—"
            if bed.lithology_type_id:
                for lt in self._lithology_types:
                    if lt.id == bed.lithology_type_id:
                        litho_name = lt.name
                        break
            elif bed.lithology_free:
                litho_name = bed.lithology_free

            sl = f"{bed.sea_level_value:.1f}" if bed.sea_level_value is not None else "auto"
            items = [
                str(display_order_map[bed.id]),
                str(bed.bed_number),
                f"{bed.base_height_m:.2f}",
                f"{bed.top_height_m:.2f}",
                litho_name,
                bed.geological_age or "—",
                bed.contact_type or "solid",
                bed.systems_tract or "—",
                sl,
                bed.notes or "",
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.beds_table.setItem(row, col, item)

            move_widget = QWidget()
            hl = QHBoxLayout(move_widget)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(4)
            hl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_up = QPushButton("▲")
            btn_up.setFixedSize(20, 20)
            btn_up.setStyleSheet("font-size: 10px; padding: 0px; border: 1px solid #ccc; border-radius: 2px;")
            btn_up.setToolTip("Move Up")
            btn_up.clicked.connect(lambda checked, bid=bed.id: self._move_bed(bid, -1))
            
            btn_dn = QPushButton("▼")
            btn_dn.setFixedSize(20, 20)
            btn_dn.setStyleSheet("font-size: 10px; padding: 0px; border: 1px solid #ccc; border-radius: 2px;")
            btn_dn.setToolTip("Move Down")
            btn_dn.clicked.connect(lambda checked, bid=bed.id: self._move_bed(bid, 1))
            
            hl.addWidget(btn_up)
            hl.addWidget(btn_dn)
            self.beds_table.setCellWidget(row, 10, move_widget)

    def _move_bed(self, bed_id: int, direction: int):
        if not self._current_section:
            return
        with get_session() as session:
            svc = StratigraphicService(session)
            svc.move_bed(bed_id, direction)
        self._on_section_selected()

    def _refresh_samples_table(self):
        display_order_map = {}
        for i, ss in enumerate(self._current_samples):
            display_order_map[ss.id] = ss.display_order if (ss.display_order and ss.display_order > 0) else i + 1

        self.samples_table.setRowCount(len(self._current_samples))
        for row, ss in enumerate(self._current_samples):
            code = ss.sample.sample_code if ss.sample else "—"
            litho = (ss.sample.lithology if ss.sample else None) or "—"
            
            bed_num = "—"
            if ss.bed_id:
                for b in self._current_beds:
                    if b.id == ss.bed_id:
                        bed_num = f"Bed #{b.bed_number}"
                        break
            
            items = [
                str(display_order_map[ss.id]),
                bed_num,
                code,
                litho,
                "—",
                ss.geological_age or "",
                ss.notes or "",
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                if col == 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.samples_table.setItem(row, col, item)

            move_widget = QWidget()
            hl = QHBoxLayout(move_widget)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(4)
            hl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            btn_up = QPushButton("▲")
            btn_up.setFixedSize(20, 20)
            btn_up.setStyleSheet("font-size: 10px; padding: 0px; border: 1px solid #ccc; border-radius: 2px;")
            btn_up.setToolTip("Move Up")
            btn_up.clicked.connect(lambda checked, sid=ss.id: self._move_sample(sid, -1))
            
            btn_dn = QPushButton("▼")
            btn_dn.setFixedSize(20, 20)
            btn_dn.setStyleSheet("font-size: 10px; padding: 0px; border: 1px solid #ccc; border-radius: 2px;")
            btn_dn.setToolTip("Move Down")
            btn_dn.clicked.connect(lambda checked, sid=ss.id: self._move_sample(sid, 1))
            
            hl.addWidget(btn_up)
            hl.addWidget(btn_dn)
            self.samples_table.setCellWidget(row, 7, move_widget)

    def _move_sample(self, section_sample_id: int, direction: int):
        if not self._current_section:
            return
        with get_session() as session:
            svc = StratigraphicService(session)
            samples = svc.list_section_samples(self._current_section.id)
            
            for i, s in enumerate(samples):
                s.display_order = i + 1
            session.commit()

            current_idx = next((i for i, s in enumerate(samples) if s.id == section_sample_id), -1)
            if current_idx == -1:
                return

            target_idx = current_idx + direction
            if 0 <= target_idx < len(samples):
                current_s = samples[current_idx]
                target_s = samples[target_idx]
                
                current_s.display_order, target_s.display_order = target_s.display_order, current_s.display_order
                session.commit()
        self._on_section_selected()

    def _refresh_log_canvas(self):
        if not getattr(self, "_current_section", None):
            self.log_canvas.set_data(None, [], [], {}, {})
            return
        
        age_offsets = {}
        if getattr(self._current_section, "log_offsets", None):
            try:
                age_offsets = json.loads(self._current_section.log_offsets)
            except Exception:
                pass

        self.log_canvas.set_data(
            self._current_section,
            self._current_beds,
            self._current_samples,
            self._bed_colors,
            self._bed_codes,
            age_offsets
        )

    def _on_new_section(self):
        with get_session() as session:
            projects = [
                SimpleNamespace(id=p.id, project_code=p.project_code, name=p.name)
                for p in session.query(Project).all()
            ]
        dlg = NewSectionDialog(projects, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        with get_session() as session:
            try:
                StratigraphicService(session).create_section(**data)
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not create section:\n{exc}")
                return
        self.refresh_data()

    def _on_edit_section(self):
        section = self._current_section_dict()
        if not section:
            return
        with get_session() as session:
            projects = [
                SimpleNamespace(id=p.id, project_code=p.project_code, name=p.name)
                for p in session.query(Project).all()
            ]
        dlg = NewSectionDialog(projects, section_data=section, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        with get_session() as session:
            try:
                StratigraphicService(session).update_section(section["id"], **data)
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not update section:\n{exc}")
                return
        self.refresh_data()

    def _on_delete_section(self):
        section = self._current_section_dict()
        if not section:
            return
        if QMessageBox.question(
            self, "Delete section",
            f"Delete section {section['section_code']} ({section['name']})?\n"
            "All beds, sample placements and interpretations will be removed."
        ) != QMessageBox.StandardButton.Yes:
            return
        with get_session() as session:
            try:
                StratigraphicService(session).delete_section(section["id"])
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not delete section:\n{exc}")
                return
        self.refresh_data()

    def _on_add_bed(self):
        if not self._current_section:
            return
            
        # Automatically suggest the next continuous base height
        suggested_base = 0.0
        if self._current_beds:
            highest_top = max((b.top_height_m for b in self._current_beds), default=0.0)
            suggested_base = highest_top
            
        dlg = AddBedDialog(self._lithology_types, suggested_base=suggested_base, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        with get_session() as session:
            try:
                StratigraphicService(session).add_bed(self._current_section.id, **data)
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not add bed:\n{exc}")
                return
        self._on_section_selected()

    def _on_edit_bed(self):
        if not self._current_beds:
            return
        row = self.beds_table.currentRow()
        if row < 0 or row >= len(self._current_beds):
            return
        bed = self._current_beds[row]
        dlg = AddBedDialog(
            self._lithology_types,
            bed_data={
                "base_height_m": bed.base_height_m,
                "top_height_m": bed.top_height_m,
                "lithology_type_id": bed.lithology_type_id,
                "geological_age": bed.geological_age,
                "contact_type": bed.contact_type,
                "systems_tract": bed.systems_tract,
                "sea_level_value": bed.sea_level_value,
                "notes": bed.notes,
            },
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        with get_session() as session:
            try:
                StratigraphicService(session).update_bed(bed.id, **data)
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not update bed:\n{exc}")
                return
        self._on_section_selected()

    def _on_bed_double_clicked(self, index):
        self._on_edit_bed()

    def _on_delete_bed(self):
        if not self._current_beds:
            return
        row = self.beds_table.currentRow()
        if row < 0 or row >= len(self._current_beds):
            return
        bed = self._current_beds[row]
        if QMessageBox.question(
            self, "Delete bed", f"Delete bed #{bed.bed_number}?"
        ) != QMessageBox.StandardButton.Yes:
            return
        with get_session() as session:
            StratigraphicService(session).delete_bed(bed.id)
        self._on_section_selected()

    def _on_place_sample(self):
        if not self._current_section:
            return
        if not self._available_samples:
            QMessageBox.information(
                self, "No samples", "No samples available in the database."
            )
            return
        if not self._current_beds:
            QMessageBox.information(
                self, "No beds", "You must add at least one bed before placing a sample."
            )
            return
        dlg = PlaceSampleDialog(self._available_samples, self._current_beds, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        if not data.get("sample_id") or not data.get("bed_id"):
            return
        with get_session() as session:
            try:
                StratigraphicService(session).place_sample(
                    self._current_section.id,
                    data["sample_id"],
                    data["bed_id"],
                    data.get("geological_age"),
                    data.get("notes"),
                    data.get("display_order"),
                )
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not place sample:\n{exc}")
                return
        self._on_section_selected()

    def _on_edit_sample(self):
        if not self._current_samples:
            return
        row = self.samples_table.currentRow()
        if row < 0 or row >= len(self._current_samples):
            return
        ss = self._current_samples[row]
        dlg = PlaceSampleDialog(
            self._available_samples,
            self._current_beds,
            placement_data={
                "sample_id": ss.sample_id,
                "bed_id": ss.bed_id,
                "display_order": ss.display_order,
                "geological_age": ss.geological_age,
                "notes": ss.notes,
            },
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        with get_session() as session:
            try:
                StratigraphicService(session).place_sample(
                    self._current_section.id,
                    data["sample_id"],
                    data["bed_id"],
                    data.get("geological_age"),
                    data.get("notes"),
                    data.get("display_order"),
                )
            except Exception as exc:
                QMessageBox.critical(self, "Error", f"Could not update placement:\n{exc}")
                return
        self._on_section_selected()

    def _on_sample_double_clicked(self, index):
        self._on_edit_sample()

    def _on_remove_sample(self):
        if not self._current_samples:
            return
        row = self.samples_table.currentRow()
        if row < 0 or row >= len(self._current_samples):
            return
        ss = self._current_samples[row]
        code = ss.sample.sample_code if ss.sample else "sample"
        if QMessageBox.question(
            self, "Remove placement", f"Remove {code} from this section?"
        ) != QMessageBox.StandardButton.Yes:
            return
        with get_session() as session:
            StratigraphicService(session).remove_sample(ss.id)
        self._on_section_selected()

    def _apply_style(self):
        self.setStyleSheet("""
            QLabel#pageTitle { font-size: 20px; font-weight: 700; color: #1a3a52; }
            QLabel#pageSubtitle { font-size: 12px; color: #556; margin-bottom: 6px; }
            QPushButton#addButton {
                background-color: #1976D2; color: white; font-weight: 600;
                border-radius: 4px; padding: 6px 14px;
            }
            QPushButton#addButton:hover { background-color: #1565C0; }
            QTableWidget { gridline-color: #E0E6ED; }
            QHeaderView::section {
                background-color: #EEF2F5; padding: 4px; font-weight: 600;
            }
        """)