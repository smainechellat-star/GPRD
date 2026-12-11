"""Evidence-led measured stratigraphic section report template."""
from datetime import datetime
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from services.report_generator.docx_engine import DocxEngine
from services.report_generator.cover_page import build_cover_page
from services.report_generator.section_builder import SectionBuilder
from services.report_generator.image_builder import ImageBuilder
from services.report_generator.citation_builder import CitationBuilder
from services.report_generator.stratigraphic_log_builder import StratigraphicLogBuilder
from services.report_generator.narrative_builder import NarrativeBuilder
from services.report_generator.report_validator import ReportValidator
from services.report_generator.sequence_framework_builder import SequenceFrameworkBuilder


class StratigraphicSectionTemplate:
    def __init__(self, context, options=None):
        self.context = context
        self.options = options or {}
        self.engine = DocxEngine()
        self.doc = self.engine.doc
        self.section = SectionBuilder(self.doc)
        self.image = ImageBuilder(self.doc)
        self.citation = CitationBuilder(self.doc)
        self.narrative = NarrativeBuilder()

    def _table(self, headers, rows, widths_cm=None, font_size=8.5):
        """Create compact tables with repeating headers and non-splitting rows."""
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        table.autofit = False
        header = table.rows[0]
        tr_pr = header._tr.get_or_add_trPr()
        repeat = OxmlElement("w:tblHeader")
        repeat.set(qn("w:val"), "true")
        tr_pr.append(repeat)

        for idx, (cell, label) in enumerate(zip(header.cells, headers)):
            cell.text = str(label)
            if widths_cm and idx < len(widths_cm):
                cell.width = Cm(widths_cm[idx])
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(1)
                paragraph.paragraph_format.space_before = Pt(1)
                for run in paragraph.runs:
                    run.bold = True
                    run.font.size = Pt(font_size)

        for values in rows:
            row = table.add_row()
            row_pr = row._tr.get_or_add_trPr()
            row_pr.append(OxmlElement("w:cantSplit"))
            for idx, (cell, value) in enumerate(zip(row.cells, values)):
                cell.text = "—" if value in (None, "") else str(value)
                if widths_cm and idx < len(widths_cm):
                    cell.width = Cm(widths_cm[idx])
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after = Pt(1)
                    paragraph.paragraph_format.space_before = Pt(1)
                    paragraph.paragraph_format.line_spacing = 1.0
                    for run in paragraph.runs:
                        run.font.size = Pt(font_size)
        self.doc.add_paragraph()
        return table

    def _bed_summary_table(self, beds, section_samples):
        """A readable five-column bed summary; detailed attributes follow as prose."""
        rows = []
        for bed in beds:
            samples_here = [
                ss.sample.sample_code for ss in section_samples
                if ss.bed_id == bed.id and getattr(ss, "sample", None)
            ]
            rows.append((
                bed.bed_number,
                f"{bed.base_height_m:.2f}–{bed.top_height_m:.2f}",
                f"{bed.top_height_m - bed.base_height_m:.2f}",
                self.narrative._lithology(bed),
                ", ".join(samples_here) or "—",
            ))
        if rows:
            self._table(
                ["Bed", "Height interval (m)", "Thickness (m)", "Lithology", "Sample(s)"],
                rows, widths_cm=[1.0, 3.2, 2.0, 5.2, 3.2], font_size=8.5,
            )

    def _sample_summary(self, sample_contexts):
        rows = []
        for ctx in sample_contexts:
            sample = ctx["sample"]
            analysis = ctx.get("analysis")
            comps = ctx.get("components") or []
            cls = ctx.get("classification")
            rows.append((
                sample.sample_code,
                getattr(sample, "lithology", None) or "—",
                f"{len(ctx.get('xpl_images', []))} XPL / {len(ctx.get('ppl_images', []))} PPL",
                "Yes" if (analysis and (comps or ctx.get("texture") or cls or getattr(analysis, "notes", None))) else "No structured result",
                cls.final_name if cls and cls.final_name else "Not classified",
            ))
        if rows:
            self._table(["Sample", "Field lithology", "Images", "Analysis record", "Classification"], rows)

    def _framework_table(self, framework):
        rows = []
        for iv in framework.intervals:
            rows.append((
                f"{iv.base_m:.2f}–{iv.top_m:.2f}", iv.bed_numbers, iv.lithology,
                iv.label, iv.as_reading, " ".join(iv.evidence[:2]), iv.confidence,
            ))
        if rows:
            self._table(
                ["Interval (m)", "Bed", "Lithology", "Interpreted tract", "A/S reading",
                 "Supporting evidence", "Confidence"],
                rows, widths_cm=[2.0, 0.8, 2.0, 2.4, 3.0, 4.4, 1.5], font_size=6.6,
            )

    def build(self):
        section = self.context["section"]
        project = self.context.get("project")
        beds = sorted(self.context.get("beds", []), key=lambda b: (b.base_height_m, b.top_height_m, b.bed_number))
        facies = self.context.get("facies", [])
        trends = self.context.get("trends", [])
        interps = self.context.get("interpretations", [])
        lib_matches = self.context.get("library_matches", [])
        sample_ctxs = self.context.get("sample_contexts", [])
        obs_by_bed = self.context.get("observations_by_bed", {})
        ss_list = self.context.get("section_samples", [])
        litho_types = self.context.get("lithology_types", [])
        references = self.context.get("references", [])
        framework = SequenceFrameworkBuilder().build(
            beds,
            self.context.get("sample_petrography"),
            {ss.sample.sample_code: ss.height_m for ss in ss_list
             if getattr(ss, "sample", None) and getattr(ss, "height_m", None) is not None},
        )
        self.context["sequence_framework"] = framework
        validation = ReportValidator(self.context, "stratigraphic_section").validate()

        build_cover_page(
            self.doc, "Stratigraphic Section Report",
            subtitle=f"{section.section_code} — {section.name}",
            institution=self.options.get("institution", "University Constantine 1"),
            author=self.options.get("author", ""),
            date_str=datetime.now().strftime("%d %B %Y"),
        )

        self.section.heading("Report scope and data quality", 1)
        status = "Preliminary report — review required" if validation["warnings"] or validation["issues"] else "Data checks passed; geological interpretation still requires expert review"
        self.section.paragraph(status, bold=True)
        for item in validation["issues"]:
            self.section.paragraph("Data error: " + item)
        for item in validation["warnings"]:
            self.section.paragraph("Data-quality note: " + item)
        self.section.paragraph("Interpretive principle: field descriptions are used to describe the complete measured succession. Petrographic conclusions are restricted to samples with registered analytical observations. Literature passages are cited as methodological context and are not treated as observations from this section.", italic=True)

        self.section.heading("1. Introduction", 1)
        intro = f"This report documents the measured stratigraphic section {section.name} ({section.section_code})."
        if project:
            intro += f" The section is associated with project {project.name}."
            if project.scientific_objectives:
                intro += f" The stated project objective is: {project.scientific_objectives}"
        if section.description:
            intro += " Section description: " + section.description
        self.section.paragraph(intro)

        self.section.heading("2. Section Information", 1)
        self.section.paragraph(self.narrative.section_information_paragraph(section, beds, ss_list))
        pairs = [
            ("Section code", section.section_code), ("Section name", section.name),
            ("Location", section.location_name), ("Formation", section.formation),
            ("Section age entry", section.stratigraphic_age),
            ("Recorded section thickness (m)", section.thickness_m),
            ("Measured datum", section.datum_description),
            ("Geologist", section.geologist), ("Section status", section.status),
        ]
        self._table(["Parameter", "Recorded value"], pairs)
        self.section.paragraph("The section thickness field and the vertical interval covered by the entered bed boundaries are reported separately. If they differ, the discrepancy must be resolved against the field log; this report does not silently rescale the section.")

        self.section.heading("3. Bed-by-Bed Description, Sample Positions and Facies", 1)
        self.section.heading("3.1. Stratigraphic Log", 2)
        try:
            out_dir = Path("output") / "reports" / "logs"
            log_path = StratigraphicLogBuilder(out_dir).build_log(
                section, beds, ss_list, litho_types,
                filename=f"log_{section.section_code}.png", framework=framework
            )
            if log_path:
                self.image.add_image(
                    log_path,
                    f"Measured lithological log of {section.name} with the systems-tract column and "
                    f"the qualitative relative sea-level curve derived in Section 3.3. The "
                    f"entered-tract column reproduces database entries; the interpreted column is "
                    f"the evidence-based reading. Sample markers use recorded sample heights.",
                    width_cm=15.7,
                )
        except Exception as exc:
            self.section.paragraph(f"The measured log could not be rendered: {exc}")

        self.section.heading("3.2. Bed intervals and field descriptions", 2)
        self._bed_summary_table(beds, ss_list)
        for bed in beds:
            details = []
            if bed.grain_size:
                details.append(f"grain size: {bed.grain_size}")
            if bed.color:
                details.append(f"colour: {bed.color}")
            if getattr(bed, "geological_age", None):
                details.append(f"recorded age: {bed.geological_age}")
            if bed.systems_tract:
                details.append(f"entered systems-tract label: {bed.systems_tract} (not independently validated)")
            obs = obs_by_bed.get(bed.id, [])
            for observation in obs:
                structure = getattr(getattr(observation, "structure", None), "name", None)
                if structure:
                    details.append(f"structure: {structure}")
                if getattr(observation, "description", None):
                    details.append(observation.description.strip())
            if bed.notes:
                details.append(f"field notes: {bed.notes.strip()}")
            if details:
                self.section.paragraph(f"Bed {bed.bed_number}: " + "; ".join(details) + ".")
        for text in self.narrative.bed_sample_facies_paragraphs(beds, obs_by_bed, ss_list, facies):
            self.section.paragraph(text)

        self.section.heading("3.3. Systems Tracts, Relative Sea Level and Accommodation", 2)
        for text in self.narrative.sequence_framework_paragraphs(framework, beds):
            self.section.paragraph(text)
        self._framework_table(framework)

        self.section.heading("4. Petrographic Image Documentation", 1)
        self._sample_summary(sample_ctxs)
        for ctx in sample_ctxs:
            sample = ctx["sample"]
            if ctx.get("xpl_images"):
                self.doc.add_heading(f"Sample {sample.sample_code} — crossed polars (XPL)", level=2)
                self.image.image_plate(ctx["xpl_images"], sample.sample_code)
            if ctx.get("ppl_images"):
                self.doc.add_heading(f"Sample {sample.sample_code} — plane-polarized light (PPL)", level=2)
                self.image.image_plate(ctx["ppl_images"], sample.sample_code)
        for text in self.narrative.microscopic_image_analysis_paragraphs(sample_ctxs):
            self.section.paragraph(text)

        self.section.heading("5. Petrographic Analysis", 1)
        for text in self.narrative.petrographic_analysis_paragraphs(sample_ctxs):
            self.section.paragraph(text)

        self.section.heading("6. Depositional Environment", 1)
        self.section.paragraph("Sample-scale environmental interpretations are reported independently from the section-scale facies evolution. An environmental label is not assigned solely from a field lithology name.")
        for text in self.narrative.depositional_environment_paragraphs(sample_ctxs):
            self.section.paragraph(text)

        self.section.heading("7. Vertical Trends and Depositional Evolution", 1)
        for text in self.narrative.stratigraphic_evolution_paragraphs(
            beds, facies, trends, interps, lib_matches, self.context.get("citation_map", {})
        ):
            self.section.paragraph(text)

        self.section.heading("8. Discussion", 1)
        self.section.paragraph(self.narrative.discussion_paragraph(section, beds, sample_ctxs, lib_matches))

        self.section.heading("9. Conclusions and Recommendations", 1)
        self.section.paragraph(self.narrative.conclusion_paragraph(section, beds, lib_matches, sample_ctxs))
        self.section.bullets([
            "Verify the section thickness against the measured base and top elevations.",
            "Add sedimentary structures, bed-contact descriptions, fossil content and palaeocurrent observations where available.",
            "Complete petrographic descriptions for additional samples before using them to support environmental interpretations.",
            "Identify sequence boundaries and maximum-flooding surfaces independently before assigning systems tracts.",
        ])

        self.citation.add_references_section(references)
        return self.doc
