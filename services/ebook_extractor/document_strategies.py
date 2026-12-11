"""Document-specific extraction policies used by the unified citation engine."""
from __future__ import annotations
from dataclasses import dataclass
from .reference_parser import extract_bibliography
from .intext_citation_parser import extract_intext_citations
from .citation_matcher import match_citations

@dataclass(frozen=True)
class ExtractionResult:
    document_type: str
    bibliography: list[dict]
    citations: list[dict]
    matched_citations: list[dict]
    statistics: dict

class DocumentStrategy:
    document_type="book"
    def extract(self,pages):
        bibliography=extract_bibliography(pages,self.document_type)
        citations=extract_intext_citations(pages,self.document_type)
        matched=match_citations(citations,bibliography)
        return ExtractionResult(self.document_type,bibliography,citations,matched,{
            "bibliography_entries":len(bibliography),"intext_citations":len(citations),
            "matched":sum(x["match_status"]=="matched" for x in matched),
            "partial":sum(x["match_status"]=="partially_matched" for x in matched),
            "unmatched":sum(x["match_status"]=="unmatched" for x in matched),
            "ambiguous":sum(x["match_status"]=="ambiguous" for x in matched),
            "requires_review":sum(bool(x["needs_human_validation"]) for x in matched),
        })

class BookExtractionStrategy(DocumentStrategy):
    document_type="book"

class PaperExtractionStrategy(DocumentStrategy):
    document_type="paper"

class UnifiedCitationEngine:
    """Selects a book or journal-paper strategy while exposing one stable API."""
    def strategy_for(self,document_type):
        kind=(document_type or "book").strip().lower()
        if kind in {"paper","article","journal","scientific_paper"}: return PaperExtractionStrategy()
        return BookExtractionStrategy()
    def extract(self,pages,document_type="book"):
        return self.strategy_for(document_type).extract(pages)
