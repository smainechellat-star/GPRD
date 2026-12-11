"""Normalized citation extraction tables. Safe to add to existing GPRD schema."""
from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database.base import Base, TimestampMixin

class ExtractedBibliographyEntry(TimestampMixin, Base):
    __tablename__="extracted_bibliography_entries"
    id: Mapped[int]=mapped_column(Integer,primary_key=True)
    source_reference_id: Mapped[int]=mapped_column(ForeignKey("bibliographic_references.id",ondelete="CASCADE"),index=True,nullable=False)
    authors: Mapped[str|None]=mapped_column(Text); year: Mapped[int|None]=mapped_column(Integer); year_suffix: Mapped[str|None]=mapped_column(String(5))
    title: Mapped[str|None]=mapped_column(Text); journal: Mapped[str|None]=mapped_column(Text); volume: Mapped[str|None]=mapped_column(String(100)); issue: Mapped[str|None]=mapped_column(String(100)); pages: Mapped[str|None]=mapped_column(String(100)); doi: Mapped[str|None]=mapped_column(String(250))
    raw_text: Mapped[str]=mapped_column(Text,nullable=False); source_pdf_page: Mapped[int|None]=mapped_column(Integer); section_index: Mapped[int]=mapped_column(Integer,default=0); confidence: Mapped[float]=mapped_column(Float,default=0.0); validation_status: Mapped[str]=mapped_column(String(30),default="needs_review")
    links: Mapped[list["CitationEntryLink"]]=relationship(back_populates="bibliography_entry",cascade="all, delete-orphan")

class ExtractedInTextCitation(TimestampMixin, Base):
    __tablename__="extracted_intext_citations"
    id: Mapped[int]=mapped_column(Integer,primary_key=True)
    source_reference_id: Mapped[int]=mapped_column(ForeignKey("bibliographic_references.id",ondelete="CASCADE"),index=True,nullable=False)
    raw_citation: Mapped[str]=mapped_column(Text,nullable=False); authors_text: Mapped[str]=mapped_column(Text,nullable=False); years_json: Mapped[str]=mapped_column(Text,nullable=False)
    pdf_page_index: Mapped[int]=mapped_column(Integer,nullable=False); printed_page_number: Mapped[str|None]=mapped_column(String(50)); context: Mapped[str|None]=mapped_column(Text); style: Mapped[str]=mapped_column(String(30),default="parenthetical"); match_status: Mapped[str]=mapped_column(String(30),default="unmatched"); needs_human_validation: Mapped[bool]=mapped_column(Boolean,default=True)
    links: Mapped[list["CitationEntryLink"]]=relationship(back_populates="intext_citation",cascade="all, delete-orphan")

class CitationEntryLink(TimestampMixin, Base):
    __tablename__="citation_entry_links"
    id: Mapped[int]=mapped_column(Integer,primary_key=True)
    intext_citation_id: Mapped[int]=mapped_column(ForeignKey("extracted_intext_citations.id",ondelete="CASCADE"),index=True,nullable=False)
    bibliography_entry_id: Mapped[int]=mapped_column(ForeignKey("extracted_bibliography_entries.id",ondelete="CASCADE"),index=True,nullable=False)
    match_method: Mapped[str]=mapped_column(String(40),default="author_year"); verified: Mapped[bool]=mapped_column(Boolean,default=False)
    intext_citation: Mapped["ExtractedInTextCitation"]=relationship(back_populates="links")
    bibliography_entry: Mapped["ExtractedBibliographyEntry"]=relationship(back_populates="links")
    __table_args__=(UniqueConstraint("intext_citation_id","bibliography_entry_id",name="uq_citation_entry_link"),)
