"""Document-aware bibliography extraction for GPRD (books and journal papers).

The parser deliberately preserves each raw entry and reports uncertainty. It does
not claim that heuristic metadata parsing is equivalent to bibliographic validation.
"""
from __future__ import annotations
import re
from dataclasses import asdict, dataclass
from typing import Iterable

YEAR_RE = re.compile(r"(?<!\d)((?:18|19|20|21)\d{2})([a-z])?(?!\d)")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
HEADING_RE = re.compile(r"^\s*(references|bibliography|literature cited|works cited|reference list|literature|references cited)\s*:?\s*$", re.I)

@dataclass
class BibliographyEntry:
    raw_text: str
    authors: str | None = None
    year: int | None = None
    year_suffix: str | None = None
    title: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None
    source_pdf_page: int | None = None
    section_index: int = 0
    confidence: float = 0.0
    validation_status: str = "needs_review"
    def to_dict(self): return asdict(self)

def _clean(s: str) -> str:
    s = (s or "").replace("\u00ad", "")
    s = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", s)
    return re.sub(r"\s+", " ", s).strip()

def _entry_start(line: str, strategy: str) -> bool:
    line = line.strip()
    if not line: return False
    # APA/Harvard author (year), numbered/Vancouver [n] Author ... year.
    if re.match(r"^(?:\[\s*\d+\s*\]|\d+[.)]\s+)?[A-ZÀ-ÖØ-Þ][\w'’.-]+(?:,|\s).{0,220}?\b(?:18|19|20|21)\d{2}[a-z]?\b", line):
        return True
    # DOI-first and author initials-first forms are retained conservatively.
    if strategy == "paper" and re.match(r"^[A-ZÀ-ÖØ-Þ][A-Za-z'’.-]+\s+[A-Z](?:\.|\s)", line) and YEAR_RE.search(line[:180]):
        return True
    return False

def _parse_entry(raw: str, page: int | None, section_index: int) -> dict:
    raw = _clean(raw)
    ym = YEAR_RE.search(raw)
    doi = DOI_RE.search(raw)
    authors = raw[:ym.start()].strip(" .,:;()[]") if ym else None
    tail = raw[ym.end():].strip(" .,:;()") if ym else ""
    # Title is a candidate only: styles differ and journal metadata may precede it.
    title = None
    if tail:
        parts = re.split(r"\.\s+(?=[A-Z0-9])", tail, maxsplit=1)
        title = parts[0].strip(" .")[:700] or None
    # A useful conservative journal/volume/pages extraction for common journal forms.
    journal = volume = issue = pages = None
    m = re.search(r"\.\s*([^\.]{3,180}),\s*(\d{1,5})(?:\(([^)]+)\))?,\s*([\w–—-]+)\s*\.", raw)
    if m:
        journal, volume, issue, pages = m.group(1).strip(), m.group(2), m.group(3), m.group(4)
    confidence = 0.68 if authors and ym else 0.25
    if doi: confidence = min(0.88, confidence + 0.12)
    return BibliographyEntry(raw, authors or None, int(ym.group(1)) if ym else None,
        ym.group(2) if ym else None, title, journal, volume, issue, pages,
        doi.group(0).rstrip(".,;)") if doi else None, page, section_index,
        confidence, "needs_review").to_dict()

def _sections(pages: list[dict], strategy: str):
    lines = [(p.get("pdf_page_index"), ln.strip()) for p in sorted(pages, key=lambda x: x.get("pdf_page_index", 0)) for ln in (p.get("text") or "").splitlines()]
    starts = [i for i, (_, line) in enumerate(lines) if HEADING_RE.match(line)]
    # Some journal PDFs use an unlabelled References heading rendered inline.
    if not starts and strategy == "paper":
        starts = [i for i, (_, line) in enumerate(lines) if re.match(r"^\s*References\s*$", line, re.I)]
    sections=[]
    for n, start in enumerate(starts):
        end = starts[n+1] if n+1 < len(starts) and strategy == "book" else len(lines)
        # For papers, stop at appendices/supplementary material after bibliography.
        body = lines[start+1:end]
        sections.append((n, body))
        if strategy == "paper": break
    return sections

def extract_bibliography(pages: Iterable[dict], document_type: str = "book") -> list[dict]:
    strategy = "paper" if str(document_type).lower() in {"paper", "article", "journal", "scientific_paper"} else "book"
    pages = list(pages)
    results=[]
    for section_index, body in _sections(pages, strategy):
        current=[]; current_page=None
        for page_no, line in body:
            if not line: continue
            if re.match(r"(?i)^\s*(appendix|supplementary (?:material|information)|author contributions|acknowledg(?:e)?ments)\b", line):
                if current: results.append(_parse_entry(" ".join(current), current_page, section_index)); current=[]
                if strategy == "paper": break
            if _entry_start(line, strategy) and current:
                results.append(_parse_entry(" ".join(current), current_page, section_index))
                current=[line]; current_page=page_no
            else:
                if not current: current_page=page_no
                current.append(line)
        if current: results.append(_parse_entry(" ".join(current), current_page, section_index))
    # De-duplicate exact repeated entries, common when chapter reference lists repeat.
    seen=set(); unique=[]
    for row in results:
        key=re.sub(r"\W+", "", row["raw_text"].lower())
        if key and key not in seen: seen.add(key); unique.append(row)
    return unique

parse_bibliography = extract_bibliography
