"""Adds report headings, paragraphs, bullets and key-value tables."""
class SectionBuilder:
    def __init__(self, doc):
        self.doc = doc

    def heading(self, text: str, level: int = 1):
        return self.doc.add_heading(text, level=level)

    def paragraph(self, text: str, bold: bool = False, italic: bool = False):
        p = self.doc.add_paragraph()
        run = p.add_run(text or "")
        run.bold = bold
        run.italic = italic
        return p

    def bullets(self, items):
        for item in items:
            if item:
                self.doc.add_paragraph(str(item), style="List Bullet")

    def key_value_table(self, pairs):
        table = self.doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"
        for k, v in pairs:
            row = table.add_row().cells
            row[0].text = str(k)
            row[1].text = "" if v is None else str(v)
        return table