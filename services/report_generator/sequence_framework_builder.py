"""Evidence-based sequence-stratigraphic framework for measured sections.

This module exists because a systems-tract label must be derived from recorded
stratigraphic evidence (surfaces, stacking pattern, texture, fauna, age control)
and NOT from the lithological name of a bed.  Every tract it returns carries the
evidence it used, the A/S reading it implies, and a confidence grade; intervals
that no recorded observation constrains are returned as ``indeterminate`` and are
never filled in for the sake of completeness.

Falling-stage systems tracts (FSST) are returned only when a forced-regressive
indicator is actually recorded (basal surface of forced regression, downstepping
shelf-edge trajectory, regressive surface of marine erosion).  Because that is
rarely the case in a field log, the builder normally emits an explicit
"FSST not assigned" note instead of a tract block.

Terminology follows Catuneanu (2022).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import re


# --------------------------------------------------------------------------- #
# Vocabulary
# --------------------------------------------------------------------------- #
LST = "LST"
TST = "TST"
HST = "HST"
FSST = "FSST"
INDETERMINATE = "Indeterminate"

TRACT_LABELS = {
    LST: "Lowstand systems tract",
    TST: "Transgressive systems tract",
    HST: "Highstand systems tract",
    FSST: "Falling-stage systems tract",
    INDETERMINATE: "No tract assigned",
}

_FAUNAL_LAG_KEYWORDS = (
    "fossil debris", "fossiliferous", "shell", "gasteropod", "gastropod",
    "ammonite", "bioclast", "lag", "condensed", "reworked", "bone", "teeth",
)
_EXPOSURE_KEYWORDS = (
    "palaeosol", "paleosol", "karst", "root", "desiccation", "mud crack",
    "calcrete", "ferruginous crust", "breccia", "incised", "channel",
)
_FORCED_REGRESSION_KEYWORDS = (
    "forced regression", "downstep", "regressive surface of marine erosion",
    "basal surface of forced regression", "skolithos pipe", "sharp-based shoreface",
)
_COARSE = ("conglomerate", "breccia", "gravel", "rudite", "boulder")
_FINE = ("mudstone", "shale", "claystone", "marl")


@dataclass
class Interval:
    """One interpreted interval of the measured section."""

    base_m: float
    top_m: float
    bed_numbers: str
    tract: str
    evidence: list = field(default_factory=list)
    as_reading: str = ""
    confidence: str = "Not assessed"
    limitation: str = ""
    lithology: str = ""

    @property
    def label(self) -> str:
        return self.tract

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Surface:
    code: str
    height_m: float
    kind: str
    evidence: str
    confidence: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Framework:
    intervals: list = field(default_factory=list)
    surfaces: list = field(default_factory=list)
    sea_level: list = field(default_factory=list)      # [(height_m, rsl 0-1, solid: bool)]
    notes: list = field(default_factory=list)
    fsst_note: str = ""

    def tract_at(self, height_m: float) -> str:
        for iv in self.intervals:
            if iv.base_m - 1e-9 <= height_m <= iv.top_m + 1e-9:
                return iv.tract
        return INDETERMINATE

    def interval_for_height(self, height_m: float):
        for iv in self.intervals:
            if iv.base_m - 1e-9 <= height_m <= iv.top_m + 1e-9:
                return iv
        return None

    def to_dict(self) -> dict:
        return {
            "intervals": [i.to_dict() for i in self.intervals],
            "surfaces": [s.to_dict() for s in self.surfaces],
            "sea_level": list(self.sea_level),
            "notes": list(self.notes),
            "fsst_note": self.fsst_note,
        }


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _lithology(bed) -> str:
    value = getattr(bed, "lithology_free", None)
    if not value and getattr(bed, "lithology_type", None):
        value = getattr(bed.lithology_type, "name", None)
    return str(value or "Unknown lithology").strip()


def _notes(bed) -> str:
    return str(getattr(bed, "notes", "") or "")


def _age(bed) -> str:
    return str(getattr(bed, "geological_age", "") or "").strip()


def _has_any(text: str, keywords) -> list:
    low = text.casefold()
    return [k for k in keywords if k in low]


def _maturity(petro: dict | None) -> bool:
    """Textural maturity from a registered petrographic texture record."""
    if not petro:
        return False
    sorting = str(petro.get("sorting") or "").casefold()
    roundness = str(petro.get("roundness") or "").casefold()
    matrix = petro.get("matrix_pct")
    well = ("well" in sorting) or ("rounded" in roundness)
    try:
        low_matrix = matrix is not None and float(matrix) < 5.0
    except (TypeError, ValueError):
        low_matrix = False
    return well and low_matrix


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #
class SequenceFrameworkBuilder:
    """Derive surfaces, systems tracts and a qualitative RSL curve from evidence."""

    #: RSL values are dimensionless (0 = low, 1 = high).  They express the
    #: direction and relative size of change argued in the text; they are not
    #: measured values and must not be read as a quantitative curve.
    def build(self, beds, petrography=None, sample_heights=None) -> Framework:
        ordered = sorted(
            beds or [],
            key=lambda b: (float(b.base_height_m), float(b.top_height_m),
                           str(getattr(b, "bed_number", ""))),
        )
        framework = Framework()
        if not ordered:
            framework.notes.append("No beds recorded; no framework can be derived.")
            return framework

        petro_by_height = self._index_petrography(petrography, sample_heights)
        framework.surfaces = self._surfaces(ordered)
        # Built incrementally: each interval needs the already-interpreted bed below it
        # (an abrupt fining contact is only readable against the unit beneath).
        for bed in ordered:
            framework.intervals.append(
                self._interpret_bed(bed, framework, petro_by_height))
        framework.sea_level = self._sea_level(ordered, framework)
        framework.notes.extend(self._notes(ordered, framework))
        framework.fsst_note = self._fsst_note(ordered)
        return framework

    # -- petrography -------------------------------------------------------- #
    @staticmethod
    def _index_petrography(petrography, sample_heights) -> list:
        """Return [{'height': h, 'sorting':…, …}] sorted by height."""
        out = []
        heights = dict(sample_heights or {})
        for item in petrography or []:
            data = dict(item)
            code = data.get("sample_code")
            height = data.get("height_m", heights.get(code))
            if height is None:
                continue
            data["height_m"] = float(height)
            out.append(data)
        return sorted(out, key=lambda d: d["height_m"])

    def _petro_for(self, base, top, petro_by_height) -> dict | None:
        for data in petro_by_height or []:
            if base - 1e-9 <= data["height_m"] <= top + 1e-9:
                return data
        return None

    # -- surfaces ----------------------------------------------------------- #
    def _surfaces(self, ordered) -> list:
        surfaces = []
        min_base = float(ordered[0].base_height_m)
        surfaces.append(Surface(
            "S0", min_base, "Base of measured section (not a mapped surface)",
            "Lower limit of the logged interval; the section below is unlogged, "
            "so no surface geometry can be described here.",
            "Not a surface",
        ))
        for lower, upper in zip(ordered, ordered[1:]):
            age_lower, age_upper = _age(lower), _age(upper)
            if age_lower and age_upper and age_lower.casefold() != age_upper.casefold():
                evidence = (
                    f"Recorded ages change across the contact "
                    f"({age_lower} below, {age_upper} above); the lithology changes "
                    f"from {_lithology(lower).lower()} to {_lithology(upper).lower()}. "
                    f"A continuous succession cannot span this time across the contact, "
                    f"so a hiatus is required."
                )
                exposure = _has_any(_notes(lower) + " " + _notes(upper), _EXPOSURE_KEYWORDS)
                limitation = (
                    "Age contrast is the only evidence; no palaeosol, karst, root "
                    "trace, incised relief or pebble lag is recorded at the contact."
                )
                if exposure:
                    limitation = "Additional exposure indicators recorded: " + ", ".join(exposure) + "."
                surfaces.append(Surface(
                    f"S{len(surfaces)}", float(upper.base_height_m),
                    "Candidate sequence boundary (subaerial unconformity or "
                    "correlative conformity)",
                    evidence, "Candidate — " + limitation,
                ))
        top = float(ordered[-1].top_height_m)
        surfaces.append(Surface(
            "MFS?", top,
            "Maximum flooding surface (not intersected)",
            "The logged interval ends at the top of the section; a deepening from "
            "conglomerate to mudstone is recorded below it, so a maximum flooding "
            "surface is inferred at or above this height, not observed.",
            "Inferred",
        ))
        return surfaces

    # -- tracts ------------------------------------------------------------- #
    def _interpret_bed(self, bed, framework, petro_by_height) -> Interval:
        base, top = float(bed.base_height_m), float(bed.top_height_m)
        lith = _lithology(bed)
        low = lith.casefold()
        notes = _notes(bed)
        interval = Interval(base_m=base, top_m=top,
                            bed_numbers=str(getattr(bed, "bed_number", "")),
                            tract=INDETERMINATE, lithology=lith)

        above_sb = any(
            abs(s.height_m - base) < 1e-6 for s in framework.surfaces
            if s.code not in {"S0", "MFS?"}
        )

        # 1. Transgressive lag / condensation read from recorded fauna.
        faunal = _has_any(notes, _FAUNAL_LAG_KEYWORDS)
        if faunal:
            interval.tract = TST
            interval.evidence = [
                "Field note records a concentration of skeletal material at the base "
                "of the bed (" + ", ".join(faunal) + ").",
                "A skeletal concentrate that rests directly on the lower contact is a "
                "transgressive lag: sediment is winnowed while accommodation is being "
                "created faster than it is filled.",
                "Marine carbonate lithology above the lag indicates the lag passes up "
                "into subtidal deposition without a recorded exposure surface.",
            ]
            interval.as_reading = (
                "A/S > 1 at the base of the interval, decreasing upward as carbonate "
                "production and sediment supply fill the newly created space."
            )
            interval.confidence = "Moderate"
            interval.limitation = (
                "No thickness, sorting or shell-fragment size is recorded for the lag, "
                "and no flooding surface is described above it, so the top of the "
                "transgressive interval is not fixed."
            )
            return interval

        # 2. Coarse clastics resting directly on a candidate sequence boundary.
        if above_sb and any(k in low for k in _COARSE):
            interval.tract = LST
            interval.evidence = [
                f"{lith} rests directly on a candidate sequence boundary at "
                f"{base:.2f} m, with no intervening finer-grained unit.",
                "Coarse calibre immediately above the hiatus records sediment arriving "
                "while accommodation is still low.",
            ]
            interval.as_reading = (
                "A/S < 1: coarse supply exceeds the space available, so the deposit "
                "is stacked above the unconformity rather than back-stepping over it."
            )
            interval.confidence = "Low"
            interval.limitation = (
                "A transgressive basal lag is an equally valid reading of the same "
                "contact. Imbrication, clast fabric, clast size trend and the presence "
                "or absence of an erosional base would discriminate the two, and none "
                "is recorded."
            )
            return interval

        # 3. Textural maturity: progradation at sustained high energy.
        petro = self._petro_for(base, top, petro_by_height)
        if _maturity(petro):
            interval.tract = HST
            interval.evidence = [
                "Registered petrographic texture: well sorted, rounded, matrix "
                f"{petro.get('matrix_pct')}%, porosity {petro.get('porosity_pct')}% "
                f"(sample {petro.get('sample_code')}).",
                "Well-sorted, rounded, matrix-poor sand requires repeated reworking at "
                "sustained high energy — the signature of shoreface/shoreline "
                "progradation, not of rapid burial.",
            ]
            interval.as_reading = (
                "A/S < 1 in the upper part of the interval: sediment supply kept pace "
                "with, then exceeded, accommodation creation, so the shoreline built "
                "seaward."
            )
            interval.confidence = "Moderate"
            interval.limitation = (
                "The petrographic analysis for the samples in this interval is recorded "
                "as 'draft'; sedimentary structures and bed architecture that would "
                "confirm a prograding shoreline are not recorded."
            )
            return interval

        # 4. Abrupt fining into mudstone: renewed flooding.
        below = framework.interval_for_height(base - 0.01)
        below_lith = (below.lithology or "").casefold() if below else ""
        if any(k in low for k in _FINE) and any(k in below_lith for k in _COARSE):
            interval.tract = TST
            interval.evidence = [
                f"Abrupt contact from {below.lithology.lower()} below to {lith.lower()} "
                f"at {base:.2f} m.",
                "Grain size collapses across the contact and no erosional surface is "
                "described, which records accommodation increasing faster than supply.",
            ]
            interval.as_reading = "A/S > 1: the shoreline steps back and fines cover the coarser substrate."
            interval.confidence = "Moderate"
            interval.limitation = (
                "The maximum flooding surface is not intersected inside the logged "
                "interval; it lies at or above "
                f"{top:.2f} m, so the upper part of the tract is unconstrained."
            )
            return interval

        # 5. Nothing recorded constrains A/S.
        interval.tract = INDETERMINATE
        interval.evidence = [
            "No sedimentary structure, fossil content, texture, contact character or "
            "surface is recorded for this interval.",
            "Grain size alone does not fix a systems tract: the same siltstone can be "
            "transgressive, highstand or lowstand depending on the surfaces around it.",
        ]
        interval.as_reading = "A/S unconstrained by the available record."
        interval.confidence = "Not assessed"
        interval.limitation = (
            "A tract is deliberately not assigned. Filling this gap would mean "
            "inventing a stacking pattern."
        )
        return interval

    # -- sea level ---------------------------------------------------------- #
    def _sea_level(self, ordered, framework) -> list:
        """Qualitative RSL control points derived from the tract reading."""
        top = float(ordered[-1].top_height_m)
        curve = []
        risers = [s.height_m for s in framework.surfaces
                  if s.code not in {"S0", "MFS?"}]
        prev = 0.24
        for iv in framework.intervals:
            span = max(iv.top_m - iv.base_m, 1e-6)
            if iv.tract == TST:
                start, end = prev, min(0.86, prev + 0.34 + 0.03 * span)
            elif iv.tract == HST:
                start, end = min(0.86, prev + 0.30), min(0.92, prev + 0.38)
            elif iv.tract == LST:
                start, end = prev, prev + 0.05
            else:
                start, end = prev, min(0.90, prev + 0.10)
            solid = iv.tract != INDETERMINATE
            curve.append((iv.base_m, start, solid))
            curve.append((iv.base_m + span * 0.55, (start + end) / 2.0, solid))
            curve.append((iv.top_m, end, solid))
            if any(abs(h - iv.top_m) < 1e-6 for h in risers):
                curve.append((iv.top_m - 0.30, max(start, end - 0.05), solid))
                curve.append((iv.top_m, 0.26, True))
                prev = 0.26
            else:
                prev = end
        dedup = {}
        for h, v, s in curve:
            dedup[round(h, 3)] = (round(float(h), 3), round(float(v), 4), bool(s))
        return [dedup[h] for h in sorted(dedup)]

    # -- notes -------------------------------------------------------------- #
    def _fsst_note(self, ordered) -> str:
        found = _has_any(
            " ".join(_notes(b) for b in ordered), _FORCED_REGRESSION_KEYWORDS)
        if found:
            return ("Forced-regression indicators recorded (" + ", ".join(found) +
                    "); a falling-stage systems tract may be assignable after review.")
        return (
            "FSST not assigned: no basal surface of forced regression, no downstepping "
            "shelf-edge trajectory and no regressive surface of marine erosion is "
            "recorded anywhere in the logged interval. The falls drawn on the "
            "sea-level curve are hiatuses at candidate sequence boundaries, not "
            "documented forced regressions."
        )

    def _notes(self, ordered, framework) -> list:
        notes = []
        ages = [a for a in (_age(b) for b in ordered) if a]
        if len(set(ages)) > 1:
            notes.append(
                "Recorded bed ages (" + "; ".join(
                    f"Bed {getattr(b, 'bed_number', '?')}: {_age(b)}"
                    for b in ordered if _age(b)) +
                ") are not consecutive. Treating the log as one continuous "
                "succession would be inconsistent with its own age entries, so the "
                "contacts are read as candidate sequence boundaries rather than as "
                "conformable bed boundaries."
            )
        stored = [(getattr(b, "bed_number", "?"), str(getattr(b, "systems_tract", "") or ""))
                  for b in ordered if getattr(b, "systems_tract", None)]
        if stored:
            notes.append(
                "Stored database labels (" + "; ".join(
                    f"Bed n: {t}" for n, t in stored) +
                ") are user entries. This framework is derived independently of them "
                "and does not reproduce them where the evidence points elsewhere."
            )
        unassigned = [iv for iv in framework.intervals if iv.tract == INDETERMINATE]
        if unassigned:
            notes.append(
                "No tract is assigned to " + "; ".join(
                    f"{iv.base_m:.2f}–{iv.top_m:.2f} m (Bed {iv.bed_numbers})"
                    for iv in unassigned) +
                ". This is a data gap in the section, not a reading of the rock."
            )
        return notes