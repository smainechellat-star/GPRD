"""Author-year in-text citation detection with per-page provenance.

Supports parenthetical and narrative author-year forms. Numbered/Vancouver
citations are detected separately and intentionally not author-year matched.
"""
from __future__ import annotations
import re
from dataclasses import asdict, dataclass

YEAR = r"(?:18|19|20|21)\d{2}[a-z]?"
PAREN = re.compile(rf"\(([^()\n]{{1,260}}?\b{YEAR}(?:\s*[,;]\s*[^()\n]{{0,120}}?\b{YEAR})*[^()\n]{{0,70}})\)")
NARRATIVE = re.compile(rf"\b([A-ZÀ-ÖØ-Þ][\w'’.-]+(?:\s+(?:and\s+[A-ZÀ-ÖØ-Þ][\w'’.-]+|&\s*[A-ZÀ-ÖØ-Þ][\w'’.-]+|et\s+al\.?))?)\s*\(({YEAR}(?:\s*[,;]\s*{YEAR})*)\)")
NUMERIC = re.compile(r"\[(\d+(?:\s*[,;–-]\s*\d+)*)\]")

@dataclass
class InTextCitation:
    raw_citation: str
    authors_text: str
    years: list[str]
    pdf_page_index: int
    printed_page_number: str | None = None
    context: str = ""
    style: str = "parenthetical"
    def to_dict(self): return asdict(self)

def _parse_author_year(content: str):
    years = re.findall(YEAR, content)
    author_text = re.sub(rf"[,;]?\s*{YEAR}", "", content)
    author_text = re.sub(r"\bet\s+al\.?", "et al.", author_text, flags=re.I)
    author_text = re.sub(r"^\s*(?:see(?:\s+also)?|cf\.?|e\.g\.?)\s+", "", author_text, flags=re.I)
    author_text = re.sub(r"\s+(?:for details|for discussion|for review|among others)$", "", author_text, flags=re.I)
    author_text = re.sub(r"\s+", " ", author_text).strip(" ,;:&")
    return author_text, years

def _bibliography_start(pages):
    for p in sorted(pages, key=lambda x: x.get("pdf_page_index", 0)):
        for line in (p.get("text") or "").splitlines():
            if re.match(r"^\s*(references|bibliography|literature cited|works cited|reference list)\s*:?\s*$", line, re.I):
                return int(p.get("pdf_page_index", 0))
    return None

def extract_intext_citations(pages: list[dict], document_type: str = "book") -> list[dict]:
    boundary = _bibliography_start(pages)
    found=[]; seen=set()
    for p in sorted(pages, key=lambda x: x.get("pdf_page_index", 0)):
        page_no=int(p.get("pdf_page_index", 0))
        if boundary is not None and page_no >= boundary: continue
        text=p.get("text") or ""
        candidates=[]
        for m in PAREN.finditer(text):
            authors, years = _parse_author_year(m.group(1))
            if authors and years: candidates.append((m, authors, years, "parenthetical"))
        for m in NARRATIVE.finditer(text):
            candidates.append((m, m.group(1), re.findall(YEAR, m.group(2)), "narrative"))
        for m, authors, years, style in candidates:
            raw=m.group(0); start=max(0,m.start()-180); end=min(len(text),m.end()+180)
            context=re.sub(r"\s+", " ", text[start:end]).strip()
            key=(page_no,raw.casefold(),style)
            if key in seen: continue
            seen.add(key)
            found.append(InTextCitation(raw,authors,years,page_no,p.get("printed_page_number"),context,style).to_dict())
    return found

parse_intext_citations = extract_intext_citations
