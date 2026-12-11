"""Draws stratigraphic logs and correlation diagrams.

The log generation uses QPainter to perfectly replicate the exact visual 
output of the interactive StratigraphicLogCanvas in the UI, ensuring that 
the report image matches what the geologist sees on screen.
"""
import random
from pathlib import Path
from types import SimpleNamespace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QFont, QPainterPath, QPolygonF, QImage
)
from PySide6.QtWidgets import QWidget


# =========================================================================
# GEOLOGICAL PATTERN PAINTER (Matches UI exactly)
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
            # Using a fixed seed to ensure the random dots are consistent in the report
            rng = random.Random(42)
            for _ in range(int(rect.width() * rect.height() / 120)):
                rx = rng.randint(L, R)
                ry = rng.randint(T, B)
                painter.drawEllipse(rx, ry, rng.randint(2, 5), rng.randint(2, 5))
        elif "coal" in pattern_code:
            painter.fillRect(rect, QColor("#222222"))
            painter.setPen(QPen(QColor("#555555"), 1))
            for y in range(T, B, 4):
                painter.drawLine(L, y, R, y)

        painter.setPen(QPen(QColor("#333333"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)


# =========================================================================
# HIDDEN CANVAS RENDERER (Exact replica of StratigraphicLogCanvas)
# =========================================================================
class _LogCanvasRenderer(QWidget):
    def __init__(self):
        super().__init__()
        self.section = None
        self.beds, self.samples = [], []
        self._bed_colors, self._bed_codes = {}, {}
        # Use a high zoom factor for a crisp, high-resolution report image
        self.zoom_factor = 2.5
        self.base_width, self.base_height = 1300, 1000

    def set_data(self, section, beds, samples, bed_colors, bed_codes):
        self.section, self.beds, self.samples = section, beds, samples
        self._bed_colors, self._bed_codes = bed_colors, bed_codes
        self.base_height = max(500, min(2000, int(section.thickness_m * 20))) if section.thickness_m else 600
        self.setFixedSize(int(self.base_width * self.zoom_factor), int(self.base_height * self.zoom_factor))

    def _get_auto_sea_level(self, bed):
        if getattr(bed, "sea_level_value", None) is not None: return bed.sea_level_value
        code = self._bed_codes.get(bed.lithology_type_id, "other")
        if code in ("conglomerate", "breccia"): return 10.0
        if code in ("sandstone",): return 40.0
        if code in ("siltstone",): return 60.0
        if code in ("shale", "mudstone", "marl"): return 80.0
        if code in ("limestone", "dolostone"): return 90.0
        return 50.0

    def _get_age_blocks(self, virtual_beds):
        blocks, current_age = [], None
        block_start_vh, block_end_vh = 0.0, 0.0
        for vb in virtual_beds:
            age = getattr(vb.bed, "geological_age", None)
            if not age:
                for ss in self.samples:
                    if ss.bed_id == vb.bed.id and ss.geological_age:
                        age = ss.geological_age
                        break
            if not age and getattr(self.section, "stratigraphic_age", None): age = self.section.stratigraphic_age
            if not age: age = "Unknown"

            if current_age is None:
                current_age, block_start_vh, block_end_vh = age, vb.v_base, vb.v_top
            elif age == current_age:
                block_end_vh = vb.v_top
            else:
                blocks.append((block_end_vh, block_start_vh, current_age))
                current_age, block_start_vh, block_end_vh = age, vb.v_base, vb.v_top
        if current_age is not None: blocks.append((block_end_vh, block_start_vh, current_age))
        return blocks

    def _get_bed_grain_size(self, bed):
        if not bed.lithology_type_id and not bed.lithology_free: return None
        code = self._bed_codes.get(bed.lithology_type_id, bed.lithology_free or "").lower()
        if "conglomerate" in code or "breccia" in code: return 8
        if "sandstone" in code or "sand" in code: return 4
        if "siltstone" in code or "silt" in code: return 1
        if "mudstone" in code or "shale" in code or "marl" in code: return 0
        if "limestone" in code or "dolostone" in code: return 2
        if "evaporite" in code or "gypsum" in code: return 3
        return 0

    def paintEvent(self, event):
        # Using a context manager guarantees p.end() is called, preventing the 
        # "QPaintDevice: Cannot destroy paint device that is being painted" crash.
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.fillRect(self.rect(), QColor("#FFFFFF"))
            if not self.beds: return
            p.scale(self.zoom_factor, self.zoom_factor)

            # UI exact coordinates
            x_age, x_thick, x_litho, x_sl, x_seq, x_seq_desc, x_litho_desc = 10, 80, 140, 230, 320, 400, 600
            col_age_w, col_thick_w, col_litho_w, col_sl_w, col_seq_w, col_seq_desc_w, col_litho_desc_w = 60, 50, 80, 80, 80, 200, 500
            top_margin, bottom_margin = 50, 40

            # Sort beds by display_order descending (oldest at bottom)
            sorted_beds = sorted(self.beds, key=lambda b: b.display_order, reverse=True)
            virtual_beds, current_height = [], 0.0
            for bed in sorted_beds:
                thickness = max(0.1, bed.top_height_m - bed.base_height_m)
                virtual_beds.append(SimpleNamespace(bed=bed, v_base=current_height, v_top=current_height + thickness, thickness=thickness))
                current_height += thickness
                
            total_thickness = current_height if current_height > 0 else 1.0
            scale = (self.base_height - top_margin - bottom_margin) / total_thickness
            y_for = lambda v_h: self.base_height - bottom_margin - v_h * scale

            # Headers
            p.setPen(QColor("#000"))
            p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
            for x, text in [(x_age, "Age"), (x_thick, "Thick."), (x_litho, "Lithology"), (x_sl, "Sea Level"), (x_seq, "Seq."), (x_seq_desc, "Description"), (x_litho_desc, "Lithology Description")]:
                p.drawText(int(x), 20, text)

            p.setFont(QFont("Sans Serif", 7))
            p.drawText(int(x_sl), 35, "low")
            p.drawText(int(x_sl + col_sl_w) - 15, 35, "high")
            p.drawLine(int(x_sl) + 20, 28, int(x_sl) + col_sl_w - 15, 28)

            # Age Blocks
            for top_vh, base_vh, age in self._get_age_blocks(virtual_beds):
                top_y, base_y, mid_y = y_for(top_vh), y_for(base_vh), (y_for(top_vh) + y_for(base_vh)) / 2
                
                p.setPen(QPen(QColor("#ccc"), 1, Qt.PenStyle.DashLine))
                if top_vh < total_thickness: p.drawLine(x_age, top_y, x_litho_desc + col_litho_desc_w, top_y)
                if base_vh > 0: p.drawLine(x_age, base_y, x_litho_desc + col_litho_desc_w, base_y)

                p.setPen(QPen(QColor("#333"), 1.5))
                p.drawLine(x_age + 55, top_y, x_age + 55, base_y)

                p.save()
                p.translate(x_age + 30, mid_y)
                p.rotate(-90)
                p.setPen(QColor("#000"))
                p.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
                p.drawText(-100, -10, 200, 20, Qt.AlignmentFlag.AlignCenter, age)
                p.restore()

            # Lithology & Descriptions
            for vb in virtual_beds:
                bed = vb.bed
                base_y, top_y, h_px = y_for(vb.v_base), y_for(vb.v_top), max(1, int(y_for(vb.v_base) - y_for(vb.v_top)))
                bg_color = QColor(self._bed_colors.get(bed.lithology_type_id, "#D9D9D9"))
                
                GeologicalSymbolPainter.draw_pattern(p, QRectF(x_litho, top_y, col_litho_w, h_px), self._bed_codes.get(bed.lithology_type_id, "other"), bg_color)
                
                p.setPen(QColor("#000"))
                p.setFont(QFont("Sans Serif", 8))
                if h_px > 12: p.drawText(int(x_thick), int(top_y) + 12, f"{vb.thickness:.1f} m")
                
                desc = bed.notes or bed.lithology_free or ""
                if desc and h_px > 10:
                    p.drawText(QRectF(x_litho_desc, top_y + 2, col_litho_desc_w, h_px - 4), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, desc)

            # Sea Level Curve
            points = []
            if virtual_beds:
                first_vb = virtual_beds[0]
                points.append((x_sl + (self._get_auto_sea_level(first_vb.bed) / 100.0) * col_sl_w, y_for(first_vb.v_base)))
                for vb in virtual_beds:
                    points.append((x_sl + (self._get_auto_sea_level(vb.bed) / 100.0) * col_sl_w, y_for(vb.v_top)))
            if points:
                path = QPainterPath()
                path.moveTo(points[0][0], points[0][1])
                for i in range(1, len(points)):
                    p0, p1 = points[i - 1], points[i]
                    dy = (p1[1] - p0[1]) / 2.0
                    path.cubicTo(p0[0], p0[1] + dy, p1[0], p1[1] - dy, p1[0], p1[1])
                p.setPen(QPen(QColor("#1565c0"), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

            p.setPen(QPen(QColor("#333"), 1))
            p.drawRect(x_sl, top_margin, col_sl_w, self.base_height - top_margin - bottom_margin)

            # Sequence Triangles (Systems Tracts)
            has_manual_tracts = any(getattr(vb.bed, "systems_tract", None) is not None for vb in virtual_beds)
            trends_to_draw = []
            
            if has_manual_tracts:
                current_tract, block = None, []
                for vb in virtual_beds:
                    tract = getattr(vb.bed, "systems_tract", None)
                    if tract != current_tract:
                        if current_tract and block: trends_to_draw.append((current_tract, block))
                        current_tract, block = tract, []
                    if tract: block.append(vb)
                if current_tract and block: trends_to_draw.append((current_tract, block))
            else:
                gs = [self._get_bed_grain_size(vb.bed) for vb in virtual_beds]
                last_valid = 0
                for i in range(len(gs)):
                    if gs[i] is None: gs[i] = last_valid
                    else: last_valid = gs[i]
                    
                if len(gs) > 1:
                    current_trend, start_idx = None, 0
                    for i in range(1, len(gs)):
                        delta = gs[i] - gs[i-1]
                        if delta > 0:
                            if current_trend != "regression":
                                if current_trend == "transgression": trends_to_draw.append(("TST", virtual_beds[start_idx:i]))
                                current_trend, start_idx = "regression", i - 1
                        elif delta < 0:
                            if current_trend != "transgression":
                                if current_trend == "regression": trends_to_draw.append(("HST", virtual_beds[start_idx:i]))
                                current_trend, start_idx = "transgression", i - 1
                    
                    if current_trend == "transgression": trends_to_draw.append(("TST", virtual_beds[start_idx:]))
                    elif current_trend == "regression": trends_to_draw.append(("HST", virtual_beds[start_idx:]))

            for tract, vbs in trends_to_draw:
                base_y, top_y = y_for(vbs[0].v_base), y_for(vbs[-1].v_top)
                center_x, half_width = x_seq + (col_seq_w / 2.0), (col_seq_w / 2.0) - 5
                
                if tract == "TST":
                    color, desc_text = QColor("#2196F3"), "Transgression"
                    poly = QPolygonF([QPointF(center_x - half_width, base_y), QPointF(center_x + half_width, base_y), QPointF(center_x, top_y)])
                elif tract in ("HST", "RST", "FRST", "LST"):
                    color, desc_text = QColor("#F44336"), "Regression"
                    poly = QPolygonF([QPointF(center_x - half_width, top_y), QPointF(center_x + half_width, top_y), QPointF(center_x, base_y)])
                else: continue
                    
                p.setPen(QPen(QColor("#333"), 1.5))
                p.setBrush(color)
                p.drawPolygon(poly)
                
                label_y = (top_y + base_y) / 2
                p.setPen(color)
                p.setFont(QFont("Sans Serif", 14, QFont.Weight.Bold))
                p.drawText(int(x_seq_desc), int(label_y) - 15, 300, 30, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, desc_text)

                p.setPen(QColor("#000"))
                p.setFont(QFont("Sans Serif", 8, QFont.Weight.Bold))
                p.drawText(int(x_seq), int(label_y), col_seq_w, 20, Qt.AlignmentFlag.AlignCenter, tract)

            # Sample Markers
            p.setBrush(QColor("#D32F2F"))
            p.setPen(QPen(QColor("#8B0000"), 1))
            p.setFont(QFont("Sans Serif", 8))
            for ss in self.samples:
                if vb_match := next((vb for vb in virtual_beds if vb.bed.id == ss.bed_id), None):
                    y = int(y_for((vb_match.v_base + vb_match.v_top) / 2.0))
                    p.drawEllipse(int(x_litho) + col_litho_w // 2 - 4, y - 4, 8, 8)
                    if ss.sample:
                        p.setPen(QColor("#333"))
                        p.drawText(int(x_litho) + col_litho_w + 5, y + 4, ss.sample.sample_code)
                        p.setPen(QPen(QColor("#8B0000"), 1))
                        p.setBrush(QColor("#D32F2F"))


# =========================================================================
# REPORT LOG BUILDER
# =========================================================================
class StratigraphicLogBuilder:
    def __init__(self, output_dir):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build_log(self, section, beds, sample_positions, lithology_types, filename="stratigraphic_log.png", framework=None):
        """Renders the log to a PNG using the exact UI QPainter logic (headless safe)."""
        bed_colors = {lt.id: (lt.color_hex or "#D9D9D9") for lt in lithology_types}
        bed_codes = {lt.id: lt.code for lt in lithology_types}

        beds_ns = [SimpleNamespace(
            id=b.id, bed_number=b.bed_number, 
            base_height_m=float(b.base_height_m), top_height_m=float(b.top_height_m), 
            lithology_type_id=b.lithology_type_id, lithology_free=b.lithology_free, 
            contact_type=getattr(b, "contact_type", "solid") or "solid", 
            systems_tract=getattr(b, "systems_tract", None), 
            sea_level_value=float(b.sea_level_value) if getattr(b, "sea_level_value", None) is not None else None, 
            notes=b.notes, geological_age=getattr(b, "geological_age", None), 
            display_order=int(getattr(b, "display_order", 0) or 0)
        ) for b in beds]

        samples_ns = [SimpleNamespace(
            id=getattr(ss, "id", 0), height_m=float(getattr(ss, "height_m", 0.0)), 
            geological_age=getattr(ss, "geological_age", None), notes=getattr(ss, "notes", None), 
            sample_id=getattr(ss, "sample_id", None), display_order=int(getattr(ss, "display_order", 0) or 0), 
            bed_id=getattr(ss, "bed_id", None), 
            sample=SimpleNamespace(sample_code=ss.sample.sample_code) if hasattr(ss, "sample") and ss.sample else None
        ) for ss in sample_positions]

        section_ns = SimpleNamespace(
            thickness_m=float(section.thickness_m) if section.thickness_m else 600.0, 
            stratigraphic_age=section.stratigraphic_age
        )

        canvas = _LogCanvasRenderer()
        canvas.set_data(section_ns, beds_ns, samples_ns, bed_colors, bed_codes)

        out_path = self.output_dir / filename
        
        # Using canvas.render(image) handles the QPainter lifecycle internally, 
        # preventing memory leaks or crashes during headless rendering.
        image = QImage(canvas.size(), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.white)
        canvas.render(image)
        image.save(str(out_path))
        return str(out_path)

    def build_correlation_diagram(self, sections_data, filename="correlation.png"):
        """Draws multiple sections side-by-side with connecting correlation lines."""
        if not sections_data: return None
        
        fig, axes = plt.subplots(1, len(sections_data), figsize=(5 * len(sections_data), 12))
        if len(sections_data) == 1: axes = [axes]

        tract_coords = {}

        for i, (ax, ctx) in enumerate(zip(axes, sections_data)):
            section, beds = ctx["section"], ctx["beds"]
            max_h = section.thickness_m or 100
            
            ax.set_title(section.name, fontsize=14, fontweight="bold", pad=20)
            ax.set_ylim(0, max_h * 1.05)
            ax.set_xlim(0, 1)
            ax.set_xticks([])
            ax.set_ylabel("Height (m)", fontsize=12)
            
            if not beds: continue

            for bed in beds:
                base = bed.base_height_m or 0
                top = bed.top_height_m or base
                height = top - base
                
                code = (bed.lithology_free or "").lower().replace(" ", "_") if not bed.lithology_type_id else "other"
                color = "#D9D9D9"
                if "limestone" in code: color = "#BDD7EE"
                elif "sandstone" in code: color = "#FFE699"
                elif "shale" in code or "mudstone" in code: color = "#A6A6A6"
                
                ax.add_patch(Rectangle((0.1, base), 0.8, height, facecolor=color, edgecolor="black", linewidth=1))
                ax.text(0.05, (base + top) / 2, bed.lithology_free or "—", ha="right", va="center", fontsize=9, fontweight="bold")
                
                if getattr(bed, "systems_tract", None):
                    tract_label = f"{bed.systems_tract}_{i}"
                    mid = (base + top) / 2
                    ax.text(0.5, mid, bed.systems_tract, ha="center", va="center", fontsize=10, color="red", fontweight="bold")
                    
                    if tract_label not in tract_coords: tract_coords[tract_label] = []
                    tract_coords[tract_label].append((i, mid))

            ax.axhline(max_h, color="gray", linestyle="--", linewidth=1, alpha=0.5)
            ax.text(0.5, max_h + 1, "Top Surface", ha="center", fontsize=8, color="gray")
                
        plt.tight_layout()
        out = self.output_dir / filename
        fig.savefig(out, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return str(out)