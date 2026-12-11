"""Creates academic A4 DOCX reports with headers, footers and page numbering."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from .document_styles import apply_document_styles


def _add_page_field(paragraph):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    value = OxmlElement("w:t")
    value.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(separate)
    run._r.append(value)
    run._r.append(end)


class DocxEngine:
    def __init__(self, font_name="Times New Roman", font_size=12):
        self.doc = Document()
        apply_document_styles(self.doc, font_name, font_size)
        for section in self.doc.sections:
            section.page_height = Cm(29.7)
            section.page_width = Cm(21.0)
            section.top_margin = Cm(2.3)
            section.bottom_margin = Cm(2.3)
            section.left_margin = Cm(2.7)
            section.right_margin = Cm(2.2)
            section.different_first_page_header_footer = True
            header = section.header.paragraphs[0]
            header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = header.add_run("GPRD | Stratigraphic Section Report")
            run.italic = True
            run.font.size = Pt(8)
            footer = section.footer.paragraphs[0]
            footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
            footer.add_run("University Constantine 1  •  Page ").font.size = Pt(8)
            _add_page_field(footer)
            for r in footer.runs:
                r.font.size = Pt(8)

    def save(self, path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(p))
        return str(p)
