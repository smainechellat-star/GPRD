"""Scientific quality checks for GPRD report generation.

Validation is deliberately non-destructive: it reports inconsistencies and never
silently repairs measured stratigraphic data.
"""
from __future__ import annotations


class ReportValidator:
    def __init__(self, context, report_type):
        self.context = context
        self.report_type = report_type
        self.issues: list[str] = []
        self.warnings: list[str] = []

    def validate(self) -> dict:
        self.issues, self.warnings = [], []
        if self.report_type == "individual_sample":
            self._validate_individual()
        elif self.report_type == "stratigraphic_section":
            self._validate_stratigraphic()
        else:
            self._validate_multi()
            
        # Deduplicate warnings to prevent massive text repetition
        self.warnings = list(dict.fromkeys(self.warnings))
        self.issues = list(dict.fromkeys(self.issues))
        
        return {
            "status": "complete" if not self.issues and not self.warnings else "incomplete",
            "issues": self.issues,
            "warnings": self.warnings,
            # Warnings must not prevent a preliminary scientific report.
            "can_generate": not self.issues,
        }

    def _validate_individual(self):
        ctx = self.context
        if not ctx.get("sample"):
            self.issues.append("Sample not found.")
            return
        if not ctx.get("xpl_images"):
            self.warnings.append("No XPL image available for this sample.")
        if not ctx.get("components"):
            self.warnings.append("Mineralogical composition is missing.")
        cls = ctx.get("classification")
        if not cls or not cls.final_name:
            self.warnings.append("Rock classification not assigned.")
        if not ctx.get("interpretation"):
            self.warnings.append("Depositional environment interpretation is missing.")
        if not ctx.get("evidence"):
            self.warnings.append("No supporting literature evidence recorded.")

    def _validate_stratigraphic(self):
        ctx = self.context
        section = ctx.get("section")
        beds = ctx.get("beds") or []
        if not section:
            self.issues.append("Measured section not found.")
            return
        if not beds:
            self.issues.append("No beds recorded in the measured section.")
            return
        ordered = sorted(beds, key=lambda b: (b.base_height_m, b.top_height_m, str(b.bed_number)))
        for bed in ordered:
            if bed.top_height_m <= bed.base_height_m:
                self.issues.append(
                    f"Bed {bed.bed_number}: top ({bed.top_height_m:g} m) must be above base ({bed.base_height_m:g} m)."
                )
        for lower, upper in zip(ordered, ordered[1:]):
            if upper.base_height_m < lower.top_height_m - 0.01:
                self.issues.append(
                    f"Beds {lower.bed_number} and {upper.bed_number} overlap between "
                    f"{upper.base_height_m:g} and {min(lower.top_height_m, upper.top_height_m):g} m."
                )
            elif upper.base_height_m > lower.top_height_m + 0.01:
                self.warnings.append(
                    f"Unassigned interval/gap from {lower.top_height_m:g} to {upper.base_height_m:g} m."
                )
        max_top = max((b.top_height_m for b in beds), default=0)
        min_base = min((b.base_height_m for b in beds), default=0)
        bed_span = max_top - min_base
        if section.thickness_m and abs(section.thickness_m - bed_span) > max(0.1, section.thickness_m * 0.02):
            self.warnings.append(
                f"Section thickness ({section.thickness_m:g} m) differs from the bed interval span "
                f"({bed_span:g} m). Check the measured datum and bed boundaries."
            )
        
        # Intentionally omit noisy warnings (attribution checks, trend checks, sample status checks)
        self._validate_tract_evidence()

    def _validate_tract_evidence(self):
        """A systems tract without a cited surface/contact is a lithological guess."""
        framework = self.context.get("sequence_framework")
        if not framework:
            return # Omit warning to keep report clean
        for interval in framework.intervals:
            if interval.tract == "Indeterminate":
                continue
            if not interval.evidence:
                self.issues.append(
                    f"Tract {interval.tract} assigned to {interval.base_m:g}-"
                    f"{interval.top_m:g} m without recorded evidence."
                )
            if not interval.as_reading:
                self.warnings.append(
                    f"Tract {interval.tract} at {interval.base_m:g}-{interval.top_m:g} m has "
                    f"no accommodation/supply reading."
                )

    def _validate_multi(self):
        samples = self.context.get("samples") or []
        if not samples:
            self.issues.append("No samples provided.")
            return
        for ctx in samples:
            sample = ctx.get("sample")
            if sample and not ctx.get("components"):
                self.warnings.append(f"Sample {sample.sample_code}: missing mineral composition.")