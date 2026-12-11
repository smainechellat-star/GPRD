"""Scientific tables (mineral composition, texture, classification)."""
class TableBuilder:
    def __init__(self, doc):
        self.doc = doc

    def mineral_composition_table(self, components, caption: str = None):
        if caption:
            self.doc.add_paragraph().add_run(caption).bold = True

        table = self.doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        headers = ["Mineral / Component", "Category", "Abundance (%)", "Source"]
        hdr = table.rows[0].cells
        for i, h in enumerate(headers):
            hdr[i].text = h
            for p in hdr[i].paragraphs:
                for r in p.runs:
                    r.bold = True

        total = 0.0
        for c in components:
            row = table.add_row().cells
            row[0].text = c.name or ""
            row[1].text = c.category or ""
            row[2].text = f"{c.percentage:.1f}" if c.percentage is not None else "—"
            row[3].text = c.source or ""
            if c.percentage:
                total += c.percentage

        row = table.add_row().cells
        row[0].text = "Total"
        row[2].text = f"{total:.1f}"
        return table

    def texture_table(self, texture, caption: str = None):
        if not texture:
            return None
        if caption:
            self.doc.add_paragraph().add_run(caption).bold = True
        table = self.doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "Parameter"
        table.rows[0].cells[1].text = "Value"
        pairs = [
            ("Grain size", texture.grain_size_desc),
            ("Sorting", texture.sorting),
            ("Roundness", texture.roundness),
            ("Matrix %", texture.matrix_percent),
            ("Cement %", texture.cement_percent),
            ("Porosity %", texture.porosity_percent),
            ("Notes", texture.notes),
        ]
        for k, v in pairs:
            if v is None:
                continue
            row = table.add_row().cells
            row[0].text = k
            row[1].text = str(v)
        return table

    def classification_table(self, classification, caption: str = None):
        if not classification:
            return None
        if caption:
            self.doc.add_paragraph().add_run(caption).bold = True
        table = self.doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "Scheme"
        table.rows[0].cells[1].text = "Result"
        pairs = [
            ("Final classification", classification.final_name),
            ("Final scheme", classification.final_scheme),
            ("Wentworth", classification.wentworth_class),
            ("Dott (1964)", classification.dott_name),
            ("Folk (1974)", classification.folk_name),
            ("Dunham (1962)", classification.dunham_name),
            ("Embry & Klovan (1971)", classification.embry_klovan_name),
            ("Folk carbonate", classification.folk_carbonate_name),
            ("Schmid (1981)", classification.schmid_name),
            ("Evaporite", classification.evaporite_name),
            ("Justification", classification.justification),
            ("Validated", "Yes" if classification.is_validated else "No"),
        ]
        for k, v in pairs:
            if not v:
                continue
            row = table.add_row().cells
            row[0].text = k
            row[1].text = str(v)
        return table