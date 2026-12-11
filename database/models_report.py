"""
GPRD - Report Generator database models.
Stores generated report metadata, sections, assets, citations and templates.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin


REPORT_TYPES = (
    "individual_sample",
    "comparative_samples",
    "stratigraphic_section",
    "integrated_geological",
)
REPORT_STATUSES = ("draft", "generated", "archived", "failed")
REPORT_FORMATS = ("DOCX", "PDF", "BOTH")


class Report(TimestampMixin, Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    report_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    author: Mapped[str | None] = mapped_column(String(150), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)

    file_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    file_format: Mapped[str] = mapped_column(String(10), nullable=False, default="DOCX")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    report_date: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, default=datetime.utcnow
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    sections: Mapped[list["ReportSection"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True
    )
    assets: Mapped[list["ReportAsset"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True
    )
    citations: Mapped[list["ReportCitation"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True
    )


class ReportSection(TimestampMixin, Base):
    __tablename__ = "report_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_key: Mapped[str] = mapped_column(String(60), nullable=False)
    section_title: Mapped[str] = mapped_column(String(200), nullable=False)
    section_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_included: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)

    report: Mapped["Report"] = relationship(back_populates="sections")

    __table_args__ = (
        UniqueConstraint("report_id", "section_key", name="uq_report_section_key"),
    )


class ReportAsset(TimestampMixin, Base):
    __tablename__ = "report_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_type: Mapped[str] = mapped_column(String(20), nullable=False, default="image")
    file_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    figure_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sample_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    section_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    source_image_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_key: Mapped[str | None] = mapped_column(String(60), nullable=True)

    report: Mapped["Report"] = relationship(back_populates="assets")


class ReportCitation(TimestampMixin, Base):
    __tablename__ = "report_citations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reference_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("bibliographic_references.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    page_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("reference_pages.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    citation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_number_pdf: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_number_printed: Mapped[str | None] = mapped_column(String(50), nullable=True)
    context_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    section_key: Mapped[str | None] = mapped_column(String(60), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    report: Mapped["Report"] = relationship(back_populates="citations")


class ReportTemplate(TimestampMixin, Base):
    __tablename__ = "report_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    report_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    default_page_size: Mapped[str] = mapped_column(String(10), nullable=False, default="A4")
    default_orientation: Mapped[str] = mapped_column(String(20), nullable=False, default="portrait")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)