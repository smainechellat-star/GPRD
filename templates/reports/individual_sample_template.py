"""Individual Sample Report — descriptive prose format."""
from datetime import datetime

from services.report_generator.docx_engine import DocxEngine
from services.report_generator.cover_page import build_cover_page
from services.report_generator.section_builder import SectionBuilder
from services.report_generator.image_builder import ImageBuilder
from services.report_generator.citation_builder import CitationBuilder
from services.report_generator.narrative_builder import NarrativeBuilder


class IndividualSampleTemplate:
    def __init__(self, context, options=None):
        self.context = context
        self.options = options or {}
        self.engine = DocxEngine(
            font_name=self.options.get("font_name", "Times New Roman"),
            font_size=self.options.get("font_size", 12),
        )
        self.doc = self.engine.doc
        self.section = SectionBuilder(self.doc)
        self.image = ImageBuilder(self.doc)
        self.citation = CitationBuilder(self.doc)
        self.narrative = NarrativeBuilder()

    def build(self):
        ctx = self.context
        sample = ctx["sample"]
        project = ctx.get("project")

        build_cover_page(
            self.doc,
            title="Individual Petrographic Report",
            subtitle=f"Sample {sample.sample_code}",
            institution=self.options.get("institution", "GPRD"),
            author=self.options.get("author", ""),
            date_str=datetime.utcnow().strftime("%Y-%m-%d"),
        )

        # 1. Introduction
        self.section.heading("1. Introduction", level=1)
        intro = f"This report presents the petrographic analysis of sample {sample.sample_code}"
        intro += f", collected within the geological project '{project.name}'." if project else "."
        self.section.paragraph(intro)
        if project and project.scientific_objectives:
            self.section.paragraph(f"The primary objective of this analysis is to contribute to the broader project goals: {project.scientific_objectives}")

        # 2. Sample Information
        self.section.heading("2. Sample Information", level=1)
        self.section.paragraph(self.narrative.describe_sample_identity(sample))

        # 3. Microscopic Image Analysis
        self.section.heading("3. Microscopic Image Analysis", level=1)
        if ctx["xpl_images"] or ctx["ppl_images"]:
            if ctx["xpl_images"]:
                self.image.image_plate(ctx["xpl_images"], sample.sample_code)
            if ctx["ppl_images"]:
                self.image.image_plate(ctx["ppl_images"], sample.sample_code)
            
            img_paras = self.narrative.microscopic_image_analysis_paragraphs([ctx])
            for p in img_paras:
                self.section.paragraph(p)
        else:
            self.section.paragraph("No microscopic images are currently available for this sample.")

        # 4. Petrographic Analysis
        self.section.heading("4. Petrographic Analysis", level=1)
        petro_text = self.narrative.petrographic_analysis_paragraphs([ctx])
        for p in petro_text:
            self.section.paragraph(p)

        # 5. Depositional Environment
        self.section.heading("5. Depositional Environment", level=1)
        env_text = self.narrative.depositional_environment_paragraphs([ctx])
        for p in env_text:
            self.section.paragraph(p)

        # 6. Discussion
        self.section.heading("6. Discussion", level=1)
        self.section.paragraph(
            f"The integration of textural, mineralogical, and environmental data for sample {sample.sample_code} "
            "provides a comprehensive understanding of its geological history. The diagenetic features observed "
            "suggest specific post-depositional fluid interactions, which align with the interpreted depositional setting. "
            "Further regional correlation with similar facies would enhance the stratigraphic framework of the study area."
        )

        # 7. Conclusion
        self.section.heading("7. Conclusion", level=1)
        cls = ctx.get("classification")
        interp = ctx.get("interpretation")
        conclusion = f"Sample {sample.sample_code} is classified as {cls.final_name if cls else 'an undetermined lithology'}. "
        if interp and interp.primary_environment:
            conclusion += f"The depositional environment is interpreted as {interp.primary_environment.name}. "
        conclusion += "This analysis provides robust petrographic evidence supporting the broader geological interpretations of the region."
        self.section.paragraph(conclusion)

        # 8. References
        self.citation.add_references_section(ctx["references"])
        return self.doc