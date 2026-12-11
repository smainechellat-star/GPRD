"""Integrated Geological Report — descriptive prose format."""
from datetime import datetime
from pathlib import Path

from services.report_generator.docx_engine import DocxEngine
from services.report_generator.cover_page import build_cover_page
from services.report_generator.section_builder import SectionBuilder
from services.report_generator.image_builder import ImageBuilder
from services.report_generator.citation_builder import CitationBuilder
from services.report_generator.stratigraphic_log_builder import StratigraphicLogBuilder
from services.report_generator.narrative_builder import NarrativeBuilder


class IntegratedGeologicalTemplate:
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
        project = self.context["project"]
        section_ctx = self.context.get("section")

        build_cover_page(
            self.doc,
            "Integrated Geological Report",
            subtitle=f"Project: {project.name}",
            institution=self.options.get("institution", "GPRD"),
            author=self.options.get("author", ""),
            date_str=datetime.utcnow().strftime("%Y-%m-%d"),
        )

        # 1. Introduction
        self.section.heading("1. Introduction", level=1)
        self.section.paragraph(
            f"This report presents an integrated geological analysis for the {project.name} project. "
            "By combining field-based stratigraphic observations with laboratory-based petrographic analysis, "
            "this document aims to provide a holistic understanding of the basin's evolution."
        )
        if project.scientific_objectives:
            self.section.paragraph(f"Project Objectives: {project.scientific_objectives}")

        if not section_ctx:
            self.section.paragraph("No stratigraphic sections are currently linked to this project.")
            return self.doc

        section = section_ctx["section"]
        beds = section_ctx["beds"]
        sample_ctxs = section_ctx["sample_contexts"]
        litho_types = section_ctx.get("lithology_types", [])
        ss_list = section_ctx["section_samples"]
        facies = section_ctx["facies"]
        trends = section_ctx["trends"]
        interps = section_ctx["interpretations"]
        lib_matches = section_ctx.get("library_matches", [])
        obs_by_bed = section_ctx.get("observations_by_bed", {})
        citation_map = section_ctx.get("citation_map", {})

        # 2. Stratigraphic Context
        self.section.heading("2. Stratigraphic Context", level=1)
        self.section.paragraph(self.narrative.section_information_paragraph(section, beds, ss_list))
        
        try:
            out_dir = Path("output") / "reports" / "logs"
            builder = StratigraphicLogBuilder(out_dir)
            log_path = builder.build_log(section, beds, ss_list, litho_types, filename=f"integrated_log_{section.section_code}.png")
            if log_path:
                self.image.add_image(log_path, f"Integrated stratigraphic log of {section.name}.", width_cm=16.5)
        except Exception:
            pass

        # 3. Petrographic Analysis of Samples
        self.section.heading("3. Petrographic Analysis of Section Samples", level=1)
        if not sample_ctxs:
            self.section.paragraph("No samples have been analyzed from this section.")
        else:
            for ctx in sample_ctxs:
                s = ctx["sample"]
                self.section.heading(f"3.{sample_ctxs.index(ctx) + 1} {s.sample_code} (Height: {ctx['height_m']:.2f} m)", level=2)
                
                if ctx["xpl_images"]: self.image.image_plate(ctx["xpl_images"], s.sample_code)
                if ctx["ppl_images"]: self.image.image_plate(ctx["ppl_images"], s.sample_code)
                
                self.section.paragraph(self.narrative.describe_sample_identity(s))
                
                # Use the updated methods from NarrativeBuilder
                for p in self.narrative.petrographic_analysis_paragraphs([ctx]):
                    self.section.paragraph(p)
                
                for p in self.narrative.depositional_environment_paragraphs([ctx]):
                    self.section.paragraph(p)

        # 4. Depositional Evolution
        self.section.heading("4. Depositional Evolution", level=1)
        evo_paras = self.narrative.stratigraphic_evolution_paragraphs(beds, facies, trends, interps, lib_matches, citation_map)
        for p in evo_paras:
            self.section.paragraph(p)

        # 5. Discussion
        self.section.heading("5. Discussion", level=1)
        self.section.paragraph(self.narrative.discussion_paragraph(section))

        # 6. Conclusion
        self.section.heading("6. Conclusion", level=1)
        self.section.paragraph(self.narrative.conclusion_paragraph(section, beds, lib_matches))

        # 7. References
        self.citation.add_references_section(section_ctx.get("references", []))
        return self.doc