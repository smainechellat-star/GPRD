"""Inserts petrographic images with rich captions."""
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from .narrative_builder import NarrativeBuilder


class ImageBuilder:
    def __init__(self, doc):
        self.doc = doc
        self.figure_counter = 0

    def next_figure(self) -> int:
        self.figure_counter += 1
        return self.figure_counter

    def add_image(self, image_path: str, caption_text: str, width_cm: float = 12.0):
        p = Path(image_path)
        if not p.exists():
            self.doc.add_paragraph(f"[Image not found: {image_path}]")
            return None
        fig_num = self.next_figure()
        self.doc.add_picture(str(p), width=Cm(width_cm))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cap.add_run(f"Figure {fig_num}. {caption_text}")
        run.italic = True
        run.font.size = Pt(10)
        return fig_num

    def image_plate(self, images: list[dict], sample_code: str) -> None:
        """`images` are dicts (see ReportIntegrationService._image_to_dict)."""
        for img in images:
            caption = NarrativeBuilder.image_caption(sample_code, img)
            self.add_image(img["image_path"], caption)