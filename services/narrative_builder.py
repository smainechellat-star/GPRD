"""Evidence-led narrative generation for GPRD stratigraphic reports.

The builder distinguishes field observations, descriptive inferences and sequence-
stratigraphic hypotheses. Systems tracts and the sea-level curve are delegated to
SequenceFrameworkBuilder, which derives them from recorded surfaces, contacts,
texture and fauna. Raw reference-library passages are never printed: they are
summarised, and any work named inside the consulted source is labelled as a
secondary citation.
"""
from __future__ import annotations
import re


class NarrativeBuilder:
    _GRAIN_RANK = {
        "mudstone": 0, "shale": 0, "claystone": 0,
        "siltstone": 1, "silt": 1,
        "fine sandstone": 2, "sandstone": 3, "sand": 3,
        "conglomerate": 4, "breccia": 4, "gravel": 4,
    }

    # Works that are named inside the consulted book but were not themselves
    # consulted.  Anything matched here is cited as "Author (year, cited in X)".
    _SECONDARY_WORKS = {
        "miall": "Miall",
        "posamentier": "Posamentier and Allen",
        "harms": "Harms and Fahnestock",
        "simons": "Simons et al.",
        "folk": "Folk",
        "dott": "Dott",
        "van wagoner": "Van Wagoner et al.",
        "hunt and tucker": "Hunt and Tucker",
        "galloway": "Galloway",
        "embry": "Embry",
        "johannessen": "Johannessen et al.",
        "helland-hansen": "Helland-Hansen and Gjelberg",
    }

    @staticmethod
    def secondary_citations_in(text: str, consulted: str = "Catuneanu, 2022") -> list[str]:
        """Return secondary citations found in a passage of the consulted source."""
        import re as _re
        found = []
        for key, label in NarrativeBuilder._SECONDARY_WORKS.items():
            pattern = _re.escape(key) + r"[^()]{0,40}?((?:19|20)\d{2}\w?)"
            for match in _re.finditer(pattern, text or "", flags=_re.I):
                year = match.group(1)
                item = f"{label} ({year}, cited in {consulted})"
                if item not in found:
                    found.append(item)
        return found

    @staticmethod
    def _clean_ocr_text(text: str, max_len: int = 420) -> str:
        if not text:
            return ""
        text = text.replace("\x0c", " ").replace("\u00ad", "")
        text = re.sub(r"(?im)^\s*(?:figure|fig\.)\s*\d+(?:\.\d+)*.*$", " ", text)
        text = re.sub(r"(?m)^\s*\d+\s+\d+(?:\.\d+)?\s+.{0,50}$", " ", text)
        text = re.sub(r"(?m)^\s*(?:contents|references|index)\s*$", " ", text, flags=re.I)
        text = re.sub(r"\s+", " ", text).strip(" .-\t\n")
        if len(text) > max_len:
            cut = text[:max_len].rsplit(" ", 1)[0]
            text = cut.rstrip(" ,;:") + "…"
        return text

    @staticmethod
    def _lithology(bed):
        return (bed.lithology_free or (bed.lithology_type.name if getattr(bed, "lithology_type", None) else "Undetermined lithology") or "Undetermined lithology").strip()

    @staticmethod
    def section_information_paragraph(section, beds, samples) -> str:
        text = f"The measured section {section.name} ({section.section_code})"
        if section.location_name:
            text += f" is located at {section.location_name}"
        text += "."
        if section.formation:
            text += f" The recorded formation is {section.formation}."
        if section.stratigraphic_age:
            text += f" The section-level age entry is {section.stratigraphic_age}."
        if beds:
            lo = min(b.base_height_m for b in beds)
            hi = max(b.top_height_m for b in beds)
            text += f" The database contains {len(beds)} bed records spanning {lo:.2f}–{hi:.2f} m (an interval span of {hi-lo:.2f} m)."
            if section.thickness_m is not None:
                text += f" The separately recorded section thickness is {section.thickness_m:.2f} m."
        if samples:
            text += f" {len(samples)} sample(s) are registered at section level."
            liths = sorted({s.sample.lithology for s in samples if getattr(s, "sample", None) and s.sample.lithology})
            if liths:
                text += " Field/sample lithology labels include " + ", ".join(liths) + "."
        else:
            text += " No samples are currently linked to this measured section."
        return text

    @staticmethod
    def bed_sample_facies_paragraphs(beds, observations_by_bed, samples, facies) -> list[str]:
        paragraphs = []
        ordered = sorted(beds, key=lambda b: (b.base_height_m, b.top_height_m, str(b.bed_number)))
        by_bed = {}
        for ss in samples:
            if ss.bed_id:
                by_bed.setdefault(ss.bed_id, []).append(ss)
        for bed in ordered:
            lith = NarrativeBuilder._lithology(bed)
            thickness = bed.top_height_m - bed.base_height_m
            text = (f"Bed {bed.bed_number} occupies {bed.base_height_m:.2f}–{bed.top_height_m:.2f} m "
                    f"(recorded thickness {thickness:.2f} m) and is described as {lith.lower()}")
            if bed.grain_size:
                text += f", with recorded grain size {bed.grain_size}"
            if bed.color:
                text += f" and colour {bed.color}"
            if getattr(bed, "geological_age", None):
                text += f"; recorded bed age {bed.geological_age}"
            text += "."
            obs = observations_by_bed.get(bed.id, [])
            details = []
            for o in obs:
                if getattr(o, "structure", None) and o.structure.name:
                    details.append(o.structure.name)
                if o.description:
                    details.append(o.description.strip())
            if details:
                text += " Recorded sedimentary structures/observations: " + "; ".join(details) + "."
            placed = by_bed.get(bed.id, [])
            codes = [ss.sample.sample_code for ss in placed if getattr(ss, "sample", None)]
            if codes:
                text += " Associated sample(s): " + ", ".join(codes) + "."
            if bed.systems_tract:
                text += f" The database records the systems-tract label ‘{bed.systems_tract}’; this is reported as an entered interpretation and is not independently demonstrated by the lithology description alone."
            if bed.notes:
                text += " Field notes: " + bed.notes.strip()
            paragraphs.append(text)
        return paragraphs

    @staticmethod
    def microscopic_image_analysis_paragraphs(sample_contexts) -> list[str]:
        if not sample_contexts:
            return ["No petrographic image records are linked to the samples in this section."]
        paras = []
        available = []
        missing = []
        for ctx in sample_contexts:
            sample = ctx["sample"]
            xpl, ppl = ctx.get("xpl_images", []), ctx.get("ppl_images", [])
            if not xpl and not ppl:
                missing.append(sample.sample_code)
                continue
            available.append(sample.sample_code)
            bits = []
            if xpl: bits.append(f"{len(xpl)} XPL image(s)")
            if ppl: bits.append(f"{len(ppl)} PPL image(s)")
            paras.append(f"Sample {sample.sample_code}: image documentation comprises " + " and ".join(bits) + ". Image registration is not, by itself, evidence that a complete petrographic interpretation has been performed.")
        if missing:
            paras.append("No XPL/PPL images are registered for sample(s): " + ", ".join(missing) + ".")
        if available:
            paras.append(f"Image documentation is available for {len(available)} of {len(sample_contexts)} linked sample(s): " + ", ".join(available) + ".")
        return paras

    @staticmethod
    def petrographic_analysis_paragraphs(sample_contexts) -> list[str]:
        if not sample_contexts:
            return ["No petrographic sample records are linked to this section."]
        paras = []
        for ctx in sample_contexts:
            s, tex = ctx["sample"], ctx.get("texture")
            comps, cls = ctx.get("components") or [], ctx.get("classification")
            diag = ctx.get("diagenetic_components") or []
            analysis = ctx.get("analysis")
            if not (tex or comps or cls or diag or (analysis and getattr(analysis, "notes", None))):
                paras.append(f"Sample {s.sample_code}: no structured petrographic analysis is registered. No mineralogical, textural or rock-classification conclusion is drawn for this sample.")
                continue
            bits = [f"Sample {s.sample_code}."]
            if analysis:
                bits.append(f"Analysis record status: {getattr(analysis, 'status', 'not specified')}.")
                if getattr(analysis, "notes", None):
                    bits.append("Analyst notes: " + analysis.notes)
            if tex: bits.append(NarrativeBuilder.texture_narrative(tex))
            if comps: bits.append(NarrativeBuilder.mineralogy_narrative(comps, diag))
            if cls: bits.append(NarrativeBuilder.classification_narrative(cls))
            paras.append(" ".join(x for x in bits if x))
        return paras

    @staticmethod
    def depositional_environment_paragraphs(sample_contexts) -> list[str]:
        if not sample_contexts:
            return ["No sample-level depositional-environment records are linked to this section."]
        paras = []
        for ctx in sample_contexts:
            s, interp = ctx["sample"], ctx.get("interpretation")
            if not interp:
                paras.append(f"Sample {s.sample_code}: no sample-level depositional-environment interpretation has been registered. The section-scale facies evolution is discussed separately from this sample-level status.")
                continue
            env = interp.primary_environment.name if interp.primary_environment else "undetermined"
            text = f"Sample {s.sample_code}: proposed depositional environment: {env} (status: {interp.status or 'unspecified'}; evidence strength: {interp.evidence_strength or 'not recorded'})."
            if interp.reasoning:
                text += " Rationale: " + interp.reasoning
            if interp.diagnostic_features:
                diagnostic = interp.diagnostic_features
                try:
                    import json
                    payload = json.loads(diagnostic) if isinstance(diagnostic, str) else diagnostic
                    if isinstance(payload, dict):
                        useful = []
                        for key in ("final_name", "rock_family", "texture", "support_style", "candidate_facies"):
                            value = payload.get(key)
                            if value in (None, "", [], {}):
                                continue
                            if isinstance(value, dict):
                                value = ", ".join(f"{k}: {v}" for k, v in value.items() if v not in (None, "", [], {}))
                            elif isinstance(value, (list, tuple)):
                                value = ", ".join(str(v) for v in value)
                            useful.append(f"{key.replace('_', ' ')}: {value}")
                        if useful:
                            text += " Diagnostic summary: " + "; ".join(useful) + "."
                    elif isinstance(diagnostic, str) and diagnostic.strip():
                        text += " Diagnostic note: " + diagnostic.strip()[:500]
                except (ValueError, TypeError):
                    text += " Diagnostic note: " + str(diagnostic).strip()[:500]
            alts = [a.environment.name for a in ctx.get("alternatives", []) if not a.is_dismissed and a.environment]
            if alts: text += " Alternative interpretations: " + ", ".join(alts) + "."
            paras.append(text)
        return paras

    @staticmethod
    def _rank_lithology(lith):
        low = lith.lower()
        for key, value in NarrativeBuilder._GRAIN_RANK.items():
            if key in low:
                return value
        return None

    @staticmethod
    def _citation_for_match(match):
        author = (match.get("authors") or "Anonymous").strip()
        author = author.split(";")[0].split(" and ")[0].split(" & ")[0].strip()
        year = match.get("year") or "n.d."
        page = match.get("printed_page_number")
        if page in (None, ""):
            pdf_index = match.get("pdf_page_index")
            page = f"PDF p. {int(pdf_index)+1}" if pdf_index is not None else None
        return f"({author}, {year}" + (f", p. {page}" if page and not str(page).startswith("PDF") else (f", {page}" if page else "")) + ")"

    @staticmethod
    def stratigraphic_evolution_paragraphs(beds, facies, trends, interpretations, library_matches, citation_map) -> list[str]:
        paras = []
        ordered = sorted(beds, key=lambda b: (b.base_height_m, b.top_height_m, str(b.bed_number)))
        if not ordered:
            return ["The measured section contains no bed intervals from which to describe vertical evolution."]

        succession = [NarrativeBuilder._lithology(b) for b in ordered]
        paras.append("The observed base-to-top lithological succession is: " + " → ".join(succession) + ". This is a descriptive summary of the logged beds, not by itself a sequence-stratigraphic interpretation.")

        ranks = [(b, NarrativeBuilder._rank_lithology(NarrativeBuilder._lithology(b))) for b in ordered]
        valid = [(b, r) for b, r in ranks if r is not None]
        if len(valid) >= 2:
            changes = []
            for (b1, r1), (b2, r2) in zip(valid, valid[1:]):
                if r2 > r1: changes.append(("coarsening", b1, b2))
                elif r2 < r1: changes.append(("fining", b1, b2))
                else: changes.append(("no clear rank change", b1, b2))
            trend_phrases = []
            for direction, b1, b2 in changes:
                if direction != "no clear rank change":
                    trend_phrases.append(f"from {NarrativeBuilder._lithology(b1).lower()} (Bed {b1.bed_number}) to {NarrativeBuilder._lithology(b2).lower()} (Bed {b2.bed_number}) the logged clastic grain-size class becomes {direction}")
            if trend_phrases:
                paras.append("Among the clastic lithologies for which a broad grain-size ranking is possible, " + "; subsequently, ".join(trend_phrases) + ". This comparison is qualitative because exact grain-size measurements, sorting, sedimentary structures and bed architecture are not consistently supplied for every bed. Carbonate lithologies are not placed on the same siliciclastic grain-size scale.")

        liths = [NarrativeBuilder._lithology(b).lower() for b in ordered]
        carbonate_idx = next((i for i, x in enumerate(liths) if any(t in x for t in ("limestone", "dolostone", "carbonate"))), None)
        clastic_after = [x for i, x in enumerate(liths) if carbonate_idx is not None and i > carbonate_idx and any(t in x for t in ("siltstone", "sandstone", "conglomerate", "mudstone", "shale"))]
        if carbonate_idx is not None and clastic_after:
            paras.append("The occurrence of a carbonate bed below a succession of siliciclastic beds records a vertical change from carbonate-dominated sedimentation to siliciclastic deposition. This may reflect increased terrigenous sediment supply, a shift in depositional setting, or a change in carbonate production/preservation. The available lithological data do not uniquely distinguish among these mechanisms; fossil content, carbonate textures, sedimentary structures, palaeocurrents, bed contacts and regional context are needed to test them.")

        if len(valid) >= 3:
            vals = [r for _, r in valid]
            peak = max(range(len(vals)), key=lambda i: vals[i])
            if peak not in (0, len(vals)-1) and all(vals[i] <= vals[i+1] for i in range(peak)) and all(vals[i] >= vals[i+1] for i in range(peak, len(vals)-1)):
                paras.append("The ranked clastic succession shows a broad coarsening-upward trend followed by fining upward toward the top. A possible process-based explanation is an initial increase in depositional energy or sediment calibre, followed by waning energy or a shift to a lower-energy depositional setting. This is a working facies-scale hypothesis, not proof of regression, transgression or a particular systems tract.")

        if trends:
            paras.append("Manually recorded vertical trends: " + "; ".join(f"{t.trend_type.replace('_',' ')} ({t.base_height_m:.2f}–{t.top_height_m:.2f} m; confidence: {t.confidence})" + (f"; evidence: {t.evidence}" if t.evidence else "") for t in trends) + ".")
        if facies:
            fs = sorted(facies, key=lambda f: f.base_height_m)
            paras.append("Recorded facies associations, from base to top: " + "; ".join(f"{f.code} — {f.name} ({f.base_height_m:.2f}–{f.top_height_m:.2f} m)" + (f": {f.interpretation}" if f.interpretation else "") for f in fs) + ".")
        recorded_tracts = [(b, b.systems_tract) for b in ordered if b.systems_tract]
        if recorded_tracts:
            tracts = "; ".join(f"{tract} in Bed {b.bed_number}" for b, tract in recorded_tracts)
            paras.append("The stored systems-tract labels are " + tracts + ". They are database entries and are not reproduced as findings: the evidence-based assignment, its bounding surfaces and its accommodation/supply reading are given in Section 3.3, and every point where the two disagree is listed there.")
        if interpretations:
            for interp in interpretations:
                text = f"Recorded section interpretation ({interp.interpretation_type.replace('_',' ')}; status: {interp.status}): {interp.content}"
                if interp.user_comments: text += " Reviewer comments: " + interp.user_comments
                paras.append(text)

        relevant = []
        for m in library_matches or []:
            snippet = NarrativeBuilder._clean_ocr_text(m.get("text") or "", 360)
            if snippet:
                relevant.append((m, snippet))
        if relevant:
            from services.report_generator.reference_context import summarise_context
            paras.extend(summarise_context(relevant))
        else:
            paras.append("No sufficiently relevant indexed reference-library passages were retrieved for this succession. The interpretation below is therefore restricted to the recorded field descriptions and established sedimentological reasoning.")

        paras.append("Sequence-stratigraphic assessment: the systems tracts for this section are derived in Section 3.3 from the identified bounding surfaces and the accommodation/supply reading of each interval. Intervals that no recorded observation constrains are left unassigned, and no falling-stage systems tract is assigned unless a forced-regression indicator is recorded.")
        return paras

    @staticmethod
    def sequence_framework_paragraphs(section=None, beds=None, surfaces=None,
                                      contacts=None, facies=None,
                                      library_matches=None, citation_map=None,
                                      framework=None, **kwargs) -> list[str]:
        maybe_section = section
        maybe_framework = framework
        if (maybe_framework is None
                and maybe_section is not None
                and hasattr(maybe_section, "intervals")
                and hasattr(maybe_section, "surfaces")):
            maybe_framework = maybe_section
            maybe_section = None

        if maybe_framework is not None and not surfaces:
            surfaces = list(getattr(maybe_framework, "surfaces", []) or [])

        ordered = sorted(beds or [], key=lambda b: (b.base_height_m, b.top_height_m, str(b.bed_number)))
        surfaces = list(surfaces or [])
        contacts = list(contacts or [])
        facies = list(facies or [])

        code = getattr(maybe_section, "section_code", None) if maybe_section is not None else None
        prefix = f"Section {code}: " if code else ""

        paras: list[str] = [
            prefix + "the sequence-stratigraphic assessment below is derived from "
            "the bounding surfaces, bed contacts, facies stack, texture and fauna "
            "recorded against the measured beds. It does not assign a systems tract "
            "from lithology alone."
        ]

        if maybe_framework is not None:
            intervals = list(getattr(maybe_framework, "intervals", []) or [])
            assigned = [iv for iv in intervals
                        if getattr(iv, "tract", "Indeterminate") != "Indeterminate"]
            unassigned = [iv for iv in intervals
                          if getattr(iv, "tract", "Indeterminate") == "Indeterminate"]

            if assigned:
                entries = []
                for iv in assigned:
                    label = getattr(iv, "tract", "?")
                    base = float(getattr(iv, "base_m", 0.0))
                    top = float(getattr(iv, "top_m", 0.0))
                    conf = getattr(iv, "confidence", "") or ""
                    asr = getattr(iv, "as_reading", "") or ""
                    frag = f"{label} at {base:.2f}–{top:.2f} m"
                    if conf:
                        frag += f" (confidence: {conf})"
                    if asr:
                        frag += f"; A/S reading: {asr}"
                    entries.append(frag)
                paras.append(
                    "Interpreted systems tracts, derived from the evidence above: "
                    + "; ".join(entries) + "."
                )
            else:
                paras.append(
                    "No systems tract is assigned: no interval carries an evidence-"
                    "based accommodation/supply reading."
                )

            if unassigned:
                entries = []
                for iv in unassigned:
                    base = float(getattr(iv, "base_m", 0.0))
                    top = float(getattr(iv, "top_m", 0.0))
                    bed = getattr(iv, "bed_numbers", "") or ""
                    frag = f"{base:.2f}–{top:.2f} m"
                    if bed:
                        frag += f" (Bed {bed})"
                    entries.append(frag)
                paras.append(
                    "No tract is assigned to " + "; ".join(entries)
                    + ". These intervals are left unassigned because the recorded "
                    "evidence does not constrain an accommodation/supply reading; "
                    "filling the gap would mean inventing a stacking pattern."
                )

            fsst_note = getattr(maybe_framework, "fsst_note", "") or ""
            if fsst_note:
                paras.append(fsst_note)

            for note in list(getattr(maybe_framework, "notes", []) or []):
                paras.append(str(note))

        if surfaces:
            described = []
            for s in surfaces:
                code_s = getattr(s, "code", None)
                kind = (getattr(s, "surface_type", None)
                        or getattr(s, "kind", None)
                        or "surface")
                height = getattr(s, "height_m", None)
                if height is None:
                    height = getattr(s, "base_height_m", None)
                evidence = (getattr(s, "evidence", None)
                            or getattr(s, "notes", None)
                            or getattr(s, "description", None)
                            or "").strip()
                frag = (f"{code_s} {kind}" if code_s else f"{kind}")
                if height is not None:
                    try:
                        frag += f" at {float(height):.2f} m"
                    except (TypeError, ValueError):
                        pass
                if evidence:
                    frag += f" ({evidence})"
                described.append(frag)
            paras.append(
                f"{len(surfaces)} bounding surface(s) are recorded: "
                + "; ".join(described)
                + ". Each surface is reported in its descriptive role; no sequence "
                "boundary, flooding surface or maximum-flooding surface is asserted "
                "beyond what the recorded evidence supports."
            )
        else:
            paras.append(
                "No bounding surfaces are currently recorded for this section. "
                "Without a demonstrable sequence boundary, transgressive surface "
                "or maximum-flooding surface, no systems tract is assigned from "
                "surfaces alone."
            )

        if contacts:
            paras.append(
                f"{len(contacts)} bed contact(s) are recorded. Contact style "
                "(sharp, gradational, erosional, reactivation) is reported as a "
                "descriptive observation and is not used on its own to infer "
                "relative sea-level change."
            )
        else:
            paras.append(
                "Bed contacts are not recorded, so contact style cannot be used to "
                "support a systems-tract interpretation. Any systems-tract label "
                "carried in the database tables is reported as an entered "
                "interpretation, not as a finding demonstrated by this report."
            )

        if facies:
            fs = sorted(facies, key=lambda f: getattr(f, "base_height_m", 0.0))
            paras.append(
                "Recorded facies associations, from base to top: "
                + "; ".join(
                    f"{getattr(f, 'code', '—')} — {getattr(f, 'name', '')} "
                    f"({getattr(f, 'base_height_m', 0.0):.2f}–"
                    f"{getattr(f, 'top_height_m', 0.0):.2f} m)"
                    for f in fs
                )
                + ". These facies associations are the lithological evidence "
                "against which any systems-tract assignment must be checked."
            )

        paras.append(
            "Where the recorded evidence does not constrain an interval, that "
            "interval is left unassigned. In particular, no falling-stage systems "
            "tract is assigned unless a forced-regression indicator (e.g. erosional "
            "truncation, basinward shift of facies, regressive surface of erosion) "
            "is recorded, and no lowstand systems tract is assigned from lithology "
            "alone."
        )

        if ordered:
            paras.append(
                f"The {len(ordered)} bed record(s) constrain the vertical "
                "lithological succession described in the preceding "
                "stratigraphic-evolution section. Where the database systems-"
                "tract labels differ from the evidence-based reading reported "
                "here, the discrepancy is noted in the section tables."
            )
        elif maybe_framework is not None and getattr(maybe_framework, "intervals", None):
            paras.append(
                f"The framework constrains {len(maybe_framework.intervals)} "
                "interval(s) across the measured section."
            )
        else:
            paras.append(
                "The measured section contains no bed records from which a "
                "sequence-stratigraphic interpretation could be derived."
            )

        return paras

    @staticmethod
    def discussion_paragraph(section, beds=None, sample_contexts=None, library_matches=None) -> str:
        beds = sorted(beds or [], key=lambda b: b.base_height_m)
        n_analysed = sum(1 for c in (sample_contexts or []) if c.get("components") or c.get("texture") or c.get("classification"))
        n_images = sum(1 for c in (sample_contexts or []) if c.get("xpl_images") or c.get("ppl_images"))
        text = f"The discussion of {section.name} is constrained by the observations currently registered in GPRD. The measured succession contains {len(beds)} bed records, while petrographic analyses are available for {n_analysed} linked sample(s) and image documentation for {n_images} sample(s)."
        if beds:
            text += " The logged lithological changes provide a basis for describing vertical facies evolution, but do not alone establish water-depth changes, relative sea-level history or systems tracts."
        text += " Interpretations should be refined when sedimentary structures, bed contacts, fossil assemblages, palaeocurrent data, quantitative grain-size observations, carbonate microfacies and regional stratigraphic constraints are added."
        return text

    @staticmethod
    def conclusion_paragraph(section, beds, library_matches, sample_contexts=None) -> str:
        ordered = sorted(beds or [], key=lambda b: b.base_height_m)
        text = f"The measured section {section.name} ({section.section_code}) contains {len(ordered)} recorded beds."
        if ordered:
            text += " The documented base-to-top lithological succession is " + " → ".join(NarrativeBuilder._lithology(b) for b in ordered) + "."
        text += " The available records support a descriptive interpretation of lithological and, where applicable, clastic grain-size changes."
        n_analysed = sum(1 for c in (sample_contexts or []) if c.get("components") or c.get("texture") or c.get("classification"))
        if n_analysed:
            text += f" Structured petrographic data are available for {n_analysed} sample(s)."
        else:
            text += " No structured petrographic analysis is currently available for the linked samples."
        text += " A definitive depositional model and sequence-tract framework remain provisional until diagnostic sedimentary structures, facies associations, bounding surfaces and independent age/control data are documented."
        if library_matches:
            text += f" {len(library_matches)} potentially relevant reference-library passage(s) were retrieved and cited as methodological context."
        return text

    @staticmethod
    def correlation_narrative(sections_data) -> list[str]:
        paras = []
        if not sections_data: return ["No sections were provided for correlation."]
        paras.append(f"This report compares {len(sections_data)} measured sections: " + ", ".join(ctx["section"].name for ctx in sections_data) + ". Correlation requires demonstrable marker beds, bounding surfaces, biostratigraphic or other independent control; similarity of lithology alone is not proof of time equivalence.")
        for ctx in sections_data:
            sec, beds = ctx["section"], sorted(ctx["beds"], key=lambda b: b.base_height_m)
            paras.append(f"{sec.name} ({sec.section_code}): " + " → ".join(NarrativeBuilder._lithology(b) for b in beds) + ".")
        return paras

    @staticmethod
    def describe_sample_identity(sample) -> str:
        parts = [f"Sample {sample.sample_code}"]
        if sample.lithology: parts.append(f"field-described as {sample.lithology}")
        if sample.formation: parts.append(f"from {sample.formation} Formation")
        if sample.geological_age: parts.append(f"assigned age {sample.geological_age}")
        if sample.locality: parts.append(f"collected at {sample.locality}")
        return ", ".join(parts) + "."

    @staticmethod
    def image_caption(sample_code: str, image: dict) -> str:
        parts = [f"Sample {sample_code}", image.get("polarization") or ""]
        if image.get("magnification"): parts.append(f"Magnification {image['magnification']}")
        if image.get("scale_bar"): parts.append(f"Scale bar: {image['scale_bar']}")
        elif image.get("is_calibrated"): parts.append(image.get("calibration_line", "Calibrated"))
        else: parts.append("Scale not calibrated")
        return " — ".join(str(p) for p in parts if p)

    @staticmethod
    def texture_narrative(texture) -> str:
        bits = []
        for attr, label in (("grain_size_desc", "grain size"), ("sorting", "sorting"), ("roundness", "roundness")):
            value = getattr(texture, attr, None)
            if value: bits.append(f"{label}: {value}")
        for attr, label in (("matrix_percent", "matrix"), ("cement_percent", "cement"), ("porosity_percent", "porosity")):
            value = getattr(texture, attr, None)
            if value is not None: bits.append(f"{label}: {value:.1f}%")
        text = "Recorded texture: " + "; ".join(bits) + "." if bits else ""
        if texture.notes: text += " " + texture.notes
        return text

    @staticmethod
    def mineralogy_narrative(components, diagenetic_components=None) -> str:
        def compact(items):
            by_name = {}
            for component in items or []:
                name = (getattr(component, "name", None) or "Unspecified component").strip()
                value = getattr(component, "percentage", None)
                if value is not None and float(value) <= 0:
                    continue
                key = (name.casefold(), (getattr(component, "category", None) or "").casefold())
                previous = by_name.get(key)
                if previous is None or (value is not None and (previous[1] is None or float(value) > float(previous[1]))):
                    by_name[key] = (name, value)
            result = []
            for name, value in sorted(by_name.values(), key=lambda item: (-(float(item[1]) if item[1] is not None else -1), item[0].casefold())):
                result.append(f"{name} ({float(value):.1f}%)" if value is not None else name)
            return result

        parts = compact(components)
        text = "Recorded non-zero components: " + ", ".join(parts) + "." if parts else "No non-zero component abundances are recorded."
        diag = compact(diagenetic_components)
        if diag:
            text += " Recorded non-zero diagenetic components: " + ", ".join(diag) + "."
        return text

    @staticmethod
    def classification_narrative(classification) -> str:
        if not classification or not classification.final_name:
            return ""
        text = f"Recorded rock classification: {classification.final_name}"
        if classification.final_scheme:
            text += f" (scheme: {classification.final_scheme})"
        text += "."
        if classification.justification:
            just = classification.justification
            just = re.sub(r'(\b1\s+){5,}', '', just)
            text += " Justification: " + just.strip()[:600]
        return text

    @staticmethod
    def environment_narrative(interpretation, alternatives=None) -> str:
        if not interpretation:
            return "No depositional environment interpretation is recorded."
        env = interpretation.primary_environment.name if interpretation.primary_environment else "undetermined"
        text = f"Proposed depositional environment: {env} (status: {interpretation.status}; evidence strength: {interpretation.evidence_strength})."
        if interpretation.reasoning:
            text += " " + interpretation.reasoning
        if interpretation.diagnostic_features:
            text += " Diagnostic features: " + str(interpretation.diagnostic_features)[:500]
        if alternatives:
            names = [a.environment.name for a in alternatives if not a.is_dismissed and a.environment]
            if names:
                text += " Alternatives considered: " + ", ".join(names) + "."
        return text