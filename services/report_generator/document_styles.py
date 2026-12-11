"""Consistent academic DOCX styles for GPRD reports."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor


def apply_document_styles(doc, font_name="Times New Roman", font_size=12):
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = font_name
    normal.font.size = Pt(font_size)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    for level, size in ((1, 15), (2, 13), (3, 12)):
        style = styles[f"Heading {level}"]
        style.font.name = font_name
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(31, 58, 95)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(14 if level == 1 else 10)
        style.paragraph_format.space_after = Pt(6)
    for style_name in ("Caption", "Footnote Text"):
        if style_name in styles:
            styles[style_name].font.name = font_name
            styles[style_name].font.size = Pt(9)
