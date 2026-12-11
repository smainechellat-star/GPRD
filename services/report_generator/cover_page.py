"""Creates a clean academic report cover page without duplicate institution text."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt


def build_cover_page(
    doc,
    title: str,
    subtitle: str = "",
    institution: str = "",
    author: str = "",
    date_str: str = "",
) -> None:
    for _ in range(3):
        doc.add_paragraph()

    institution_text = (institution or "University Constantine 1 | Algeria").strip()
    if institution_text.casefold() == "university constantine 1":
        institution_text = "University Constantine 1 | Algeria"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(institution_text)
    run.bold = True
    run.font.size = Pt(18)

    doc.add_paragraph()
    doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(22)

    if subtitle:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(subtitle)
        run.italic = True
        run.font.size = Pt(14)

    for _ in range(6):
        doc.add_paragraph()

    if author:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"Author: {author}").font.size = Pt(12)

    if date_str:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(date_str).font.size = Pt(12)

    doc.add_page_break()
