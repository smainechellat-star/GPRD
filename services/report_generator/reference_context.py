"""Turn retrieved reference-library passages into methodological context text.

The generator used to print raw OCR fragments ("The retrieved passage from ...
discusses: <450 characters of broken text>") one after another.  That is not a
report: it exposes the retrieval machinery, keeps duplicated page numbers, and
makes every work named inside a book look like an independently consulted source.

This module summarises the retrieved passages into named concepts, keeps the page
locators of the consulted volume, and forces every other author named in the
passage into the "cited in" form.
"""
from __future__ import annotations

import re

from services.report_generator.narrative_builder import NarrativeBuilder


#: Concept labels keyed by phrases that appear in the retrieved passages.  A passage
#: is filed under the first concept whose keywords it contains; anything unmatched
#: is kept as a page reference without inventing a subject for it.
CONCEPTS = (
    ("scope and definition of the method",
     ("methodology", "introduction", "unifying theory", "stratal stacking patterns")),
    ("surfaces and the distinction from lithostratigraphy",
     ("lithostratigraph", "event-significant", "surfaces that mark changes")),
    ("facies, facies associations and facies models",
     ("facies models", "facies associations", "facies analysis")),
    ("vertical profiles and stacking trends",
     ("vertical profiles", "progradational", "retrogradational")),
    ("recognition of unconformities",
     ("subaerial unconfor", "provenance", "secondary minerals")),
)


def _page(match) -> str:
    page = match.get("printed_page_number")
    if page in (None, ""):
        index = match.get("pdf_page_index")
        return f"PDF p. {int(index) + 1}" if index is not None else "page not recorded"
    return str(page)


def _consulted_label(match) -> str:
    authors = (match.get("authors") or "Anonymous").strip().rstrip(".")
    surname = authors.split(";")[0].split(" and ")[0].split(" & ")[0].strip()
    year = match.get("year") or "n.d."
    return f"{surname} ({year})"


def _format_pages(pages) -> str:
    # Safely sort pages, ensuring the first tuple element is an integer
    # so we never compare an int to a str.
    def sort_key(p):
        if p.startswith("PDF"): return (2, str(p))
        try: return (1, int(p))
        except ValueError: return (0, str(p))
    
    unique_pages = list(dict.fromkeys(pages))
    unique_pages.sort(key=sort_key)
    
    formatted = []
    for p in unique_pages:
        if p.startswith("PDF"):
            formatted.append(p)
        else:
            formatted.append(f"p. {p}")
    return ", ".join(formatted)


def summarise_context(relevant, consulted="Catuneanu, 2022") -> list[str]:
    """Return report paragraphs describing what the consulted source supports."""
    if not relevant:
        return []

    buckets: dict[str, list] = {}
    pages: list[str] = []
    secondary: list[str] = []
    for match, snippet in relevant:
        text = (snippet or "").casefold()
        page = _page(match)
        if page not in pages:
            pages.append(page)
        for name in NarrativeBuilder.secondary_citations_in(snippet or "", consulted):
            if name not in secondary:
                secondary.append(name)
        for concept, keywords in CONCEPTS:
            if any(keyword in text for keyword in keywords):
                buckets.setdefault(concept, []).append(page)
                break

    paras = []
    label = _consulted_label(relevant[0][0])
    paras.append(
        f"The methodological concepts used in this report were taken from the one source "
        f"consulted for the purpose, {label}. The passages retrieved from it are summarised "
        f"below, grouped by concept, with the page locators of that volume. They are "
        f"methodological context: no passage is treated as an observation of this section, "
        f"and no passage is quoted as evidence for a field interpretation."
    )
    for concept, _ in CONCEPTS:
        if concept not in buckets:
            continue
        where = _format_pages(buckets[concept])
        paras.append(f"{concept.capitalize()} — supported by {label}, {where}.")

    if secondary:
        paras.append(
            "Works named inside those passages are secondary citations in this report: "
            + "; ".join(secondary)
            + ". None of them was consulted, and each is written in the text as "
              "\u201cAuthor (year, cited in " + consulted + ")\u201d. The full statement of "
              "attribution status is given in Section 10.2."
        )
    paras.append(
        f"The pages consulted in {label} were " + _format_pages(pages) + "."
    )
    return paras