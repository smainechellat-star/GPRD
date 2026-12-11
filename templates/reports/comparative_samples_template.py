"""Comparative Sample Report — descriptive prose format."""
from datetime import datetime
from pathlib import Path

from services.report_generator.docx_engine import DocxEngine
from services.report_generator.cover_page import build_cover_page
from services.report_generator.section_builder import SectionBuilder
from services.report_generator.image_builder import ImageBuilder
from services.report_generator.citation_builder import CitationBuilder
from services.report_generator.chart_builder import ChartBuilder


class ComparativeSamplesTemplate:
    def __init__(self, context, options=None):
        self.context = context
        self.options = options or {}
        self.engine = DocxEngine()
        self.doc = self.engine.doc
        self.section = SectionBuilder(self.doc)
        self.image = ImageBuilder(self.doc)
        self.citation = CitationBuilder(self.doc)

    def build(self):
        samples = self.context.get("samples") or []
        
        build_cover_page(
            self.doc,
            "Comparative Petrographic Report",
            subtitle=f"Comparative analysis of {len(samples)} samples",
            institution=self.options.get("institution", "GPRD"),
            author=self.options.get("author", ""),
            date_str=datetime.utcnow().strftime("%Y-%m-%d"),
        )

        # 1. Introduction
        self.section.heading("1. Introduction", level=1)
        self.section.paragraph(
            f"This report presents a comparative petrographic analysis of {len(samples)} samples. "
            "The objective is to identify mineralogical, textural, and environmental variations "
            "across the studied lithologies, thereby highlighting vertical or spatial trends within the succession."
        )

        # 2. Samples Overview
        self.section.heading("2. Samples Overview", level=1)
        sample_names = ", ".join([c["sample"].sample_code for c in samples if c.get("sample")])
        self.section.paragraph(
            f"The comparative study includes the following samples: {sample_names}. "
            "These samples were selected to represent the range of lithofacies present in the study area."
        )

        # 3. Mineralogical Composition Comparison
        self.section.heading("3. Mineralogical Composition Comparison", level=1)
        try:
            output_dir = Path("output") / "reports" / "charts"
            cb = ChartBuilder(output_dir)
            data = [{"sample_code": c["sample"].sample_code, "components": c["components"]} for c in samples]
            chart = cb.mineral_comparison_chart(data)
            if chart:
                self.image.add_image(
                    chart, "Comparative mineralogical composition of the analyzed samples.", width_cm=14
                )
        except Exception:
            pass

        # Write prose about the minerals
        self.section.paragraph("The mineralogical compositions reveal distinct variations between the samples. ")
        for ctx in samples:
            s = ctx["sample"]
            main_minerals = [c.name for c in ctx.get("components", []) if c.percentage and c.percentage > 5]
            if main_minerals:
                self.section.paragraph(f"Sample {s.sample_code} is notably rich in {', '.join(main_minerals)}. ")

        # 4. Classification Comparison
        self.section.heading("4. Petrographic Classification Comparison", level=1)
        for ctx in samples:
            s = ctx["sample"]
            cls = ctx.get("classification")
            name = cls.final_name if cls and cls.final_name else "Unclassified"
            self.section.paragraph(f"Sample {s.sample_code} is classified as {name}.")

        # 5. Depositional Interpretation Comparison
        self.section.heading("5. Depositional Interpretation Comparison", level=1)
        for ctx in samples:
            s = ctx["sample"]
            interp = ctx.get("interpretation")
            env = interp.primary_environment.name if interp and interp.primary_environment else "Undetermined"
            self.section.paragraph(f"The depositional environment for {s.sample_code} is interpreted as {env}.")

        # 6. Discussion
        self.section.heading("6. Discussion", level=1)
        self.section.paragraph(
            "The comparative analysis highlights significant shifts in depositional energy and provenance. "
            "Variations in mineralogical maturity and textural characteristics suggest dynamic environmental "
            "conditions, likely reflecting changes in accommodation space and sediment supply over time."
        )

        # 7. Conclusion
        self.section.heading("7. Conclusion", level=1)
        self.section.paragraph(
            f"The comparative study of {len(samples)} samples successfully delineated mineralogical and "
            "depositional trends. This data provides a solid foundation for constructing a refined "
            "stratigraphic and paleoenvironmental model for the region."
        )

        # 8. References
        all_refs = []
        for ctx in samples:
            all_refs.extend(ctx.get("references", []))
        self.citation.add_references_section(all_refs)
        return self.doc