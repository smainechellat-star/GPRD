"""Lithostratigraphic Correlation Report."""
from datetime import datetime
from pathlib import Path

from services.report_generator.docx_engine import DocxEngine
from services.report_generator.cover_page import build_cover_page
from services.report_generator.section_builder import SectionBuilder
from services.report_generator.image_builder import ImageBuilder
from services.report_generator.citation_builder import CitationBuilder
from services.report_generator.stratigraphic_log_builder import StratigraphicLogBuilder
from services.report_generator.narrative_builder import NarrativeBuilder


class CorrelationSectionTemplate:
    def __init__(self, context, options=None):
        self.context = context
        self.options = options or {}
        self.engine = DocxEngine()
        self.doc = self.engine.doc
        self.section = SectionBuilder(self.doc)
        self.image = ImageBuilder(self.doc)
        self.citation = CitationBuilder(self.doc)
        self.narrative = NarrativeBuilder()

    def build(self):
        sections_data = self.context["sections"]
        if not sections_data:
            self.section.heading("Error", level=1)
            self.section.paragraph("No valid sections were provided for correlation.")
            return self.doc

        project = sections_data[0].get("project")
        
        build_cover_page(
            self.doc,
            "Lithostratigraphic Correlation Report",
            subtitle=f"Correlation of {len(sections_data)} measured sections",
            institution=self.options.get("institution", "GPRD"),
            author=self.options.get("author", ""),
            date_str=datetime.utcnow().strftime("%Y-%m-%d"),
        )

        # 1. Introduction
        self.section.heading("1. Introduction", level=1)
        self.section.paragraph(
            "This report presents a lithostratigraphic correlation between multiple measured sections. "
            "The primary objective is to establish lateral continuity, identify sequence stratigraphic markers, "
            "and reconstruct the depositional architecture of the basin."
        )

        # 2. Correlation Diagram
        self.section.heading("2. Correlation Diagram", level=1)
        try:
            out_dir = Path("output") / "reports" / "logs"
            builder = StratigraphicLogBuilder(out_dir)
            diagram_path = builder.build_correlation_diagram(sections_data, filename="correlation_diagram.png")
            if diagram_path:
                self.image.add_image(
                    diagram_path,
                    "Lithostratigraphic correlation diagram showing lateral continuity and systems tract distribution.",
                    width_cm=17.0,
                )
        except Exception as e:
            self.section.paragraph(f"The correlation diagram could not be generated: {e}")

        # 3. Narrative Correlation Analysis
        self.section.heading("3. Correlation Analysis and Sequence Stratigraphy", level=1)
        narrative_paras = self.narrative.correlation_narrative(sections_data)
        for p in narrative_paras:
            self.section.paragraph(p)

        # 4. Section-by-Section Details
        self.section.heading("4. Detailed Section Descriptions", level=1)
        for i, ctx in enumerate(sections_data, 1):
            sec = ctx["section"]
            self.section.heading(f"4.{i} {sec.name} ({sec.section_code})", level=2)
            
            # Basic info
            self.section.paragraph(self.narrative.section_information_paragraph(sec, ctx["beds"], ctx["section_samples"]))
            
            # Systems Tracts summary
            tracts = sorted(set(b.systems_tract for b in ctx["beds"] if b.systems_tract))
            if tracts:
                self.section.paragraph(f"The sequence stratigraphic framework for this section includes the following systems tracts: {', '.join(tracts)}.")

            # Key facies
            facies = ctx["facies"]
            if facies:
                facies_text = "The identified facies associations include: "
                facies_text += "; ".join([f"{f.name} ({f.code})" for f in facies]) + "."
                self.section.paragraph(facies_text)

        # 5. Discussion
        self.section.heading("5. Discussion", level=1)
        self.section.paragraph(
            "The correlation of these sections highlights the spatial variability of the depositional system. "
            "Lateral changes in thickness and facies distribution reflect the underlying basin topography and "
            "differential subsidence rates. The recognition of correlative sequence boundaries and maximum flooding "
            "surfaces is critical for predicting reservoir or aquifer distribution across the study area."
        )

        # 6. Conclusion
        self.section.heading("6. Conclusion", level=1)
        self.section.paragraph(
            f"The lithostratigraphic correlation of {len(sections_data)} sections provides a robust regional framework. "
            "By applying sequence stratigraphic principles, we can confirm the lateral continuity of key marker beds "
            "and systems tracts. This integrated approach significantly enhances our understanding of the basin's "
            "geological evolution."
        )

        # 7. References (Combine all)
        all_refs = []
        for ctx in sections_data:
            all_refs.extend(ctx.get("references", []))
        self.citation.add_references_section(all_refs)
        
        return self.doc