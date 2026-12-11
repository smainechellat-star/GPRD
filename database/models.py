"""
GPRD - Geological database models.
"""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey,
    Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, TimestampMixin

# =========================================================
# 1. GEOLOGICAL PROJECT
# =========================================================
class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scientific_objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    study_area: Mapped[str | None] = mapped_column(String(250), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    principal_investigator: Mapped[str | None] = mapped_column(String(150), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)

    samples: Mapped[list["Sample"]] = relationship(back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    sections: Mapped[list["MeasuredSection"]] = relationship("MeasuredSection", back_populates="project", cascade="all, delete-orphan", passive_deletes=True)

    __table_args__ = (
        CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_project_dates"),
    )

# =========================================================
# 2. GEOLOGICAL SAMPLE
# =========================================================
class Sample(TimestampMixin, Base):
    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    sample_code: Mapped[str] = mapped_column(String(80), nullable=False)
    locality: Mapped[str | None] = mapped_column(String(250), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    elevation_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    formation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    geological_age: Mapped[str | None] = mapped_column(String(150), nullable=True)
    lithology: Mapped[str | None] = mapped_column(String(150), nullable=True)
    rock_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    collection_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    collector: Mapped[str | None] = mapped_column(String(150), nullable=True)
    field_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Registered", nullable=False)

    project: Mapped["Project"] = relationship(back_populates="samples")
    image_sets: Mapped[list["PetrographicImageSet"]] = relationship(back_populates="sample", passive_deletes=True)
    section_placements: Mapped[list["SectionSample"]] = relationship("SectionSample", back_populates="sample", passive_deletes=True)

    __table_args__ = (
        UniqueConstraint("project_id", "sample_code", name="uq_sample_project_code"),
        CheckConstraint("latitude IS NULL OR (latitude >= -90 AND latitude <= 90)", name="ck_sample_latitude"),
        CheckConstraint("longitude IS NULL OR (longitude >= -180 AND longitude <= 180)", name="ck_sample_longitude"),
    )

# =========================================================
# 3. PETROGRAPHIC IMAGE SET
# =========================================================
class PetrographicImageSet(TimestampMixin, Base):
    __tablename__ = "petrographic_image_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    image_set_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    sample_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("samples.id", ondelete="SET NULL"), nullable=True, index=True)
    source_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    sample: Mapped[Optional["Sample"]] = relationship(back_populates="image_sets")
    images: Mapped[list["PetrographicImage"]] = relationship(back_populates="image_set", cascade="all, delete-orphan", passive_deletes=True)

# =========================================================
# 4. PETROGRAPHIC IMAGE
# =========================================================
class PetrographicImage(TimestampMixin, Base):
    __tablename__ = "petrographic_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    image_set_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_image_sets.id", ondelete="CASCADE"), nullable=False, index=True)
    polarization: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(500), nullable=True)
    magnification: Mapped[str | None] = mapped_column(String(50), nullable=True)
    scale_bar: Mapped[str | None] = mapped_column(String(100), nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_credit: Mapped[str | None] = mapped_column(String(500), nullable=True)
    license_info: Mapped[str | None] = mapped_column(String(500), nullable=True)
    microns_per_pixel: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibration_reference_px: Mapped[float | None] = mapped_column(Float, nullable=True)

    image_set: Mapped["PetrographicImageSet"] = relationship(back_populates="images")

    __table_args__ = (
        CheckConstraint("polarization IN ('XPL', 'PPL')", name="ck_image_polarization"),
    )

# =========================================================
# 5. BIBLIOGRAPHIC REFERENCE
# =========================================================
class BibliographicReference(TimestampMixin, Base):
    __tablename__ = "bibliographic_references"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ref_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    authors: Mapped[str | None] = mapped_column(String(500), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Book")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    
    # New fields for dynamic types
    publisher: Mapped[str | None] = mapped_column(String(250), nullable=True)
    edition: Mapped[str | None] = mapped_column(String(50), nullable=True)
    journal_name: Mapped[str | None] = mapped_column(String(250), nullable=True)
    volume: Mapped[str | None] = mapped_column(String(50), nullable=True)
    issue: Mapped[str | None] = mapped_column(String(50), nullable=True)
    page_range: Mapped[str | None] = mapped_column(String(50), nullable=True)
    isbn: Mapped[str | None] = mapped_column(String(50), nullable=True)
    issn: Mapped[str | None] = mapped_column(String(50), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(250), nullable=True)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    access_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    metadata_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    library_folder: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(500), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    pages: Mapped[list["ReferencePage"]] = relationship(back_populates="reference", cascade="all, delete-orphan", passive_deletes=True)
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="reference", cascade="all, delete-orphan", passive_deletes=True)

    __table_args__ = (
        CheckConstraint("length(language) >= 2 AND length(language) <= 16", name="ck_reference_language_range"),
    )

# =========================================================
# 6. REFERENCE PAGE
# =========================================================
class ReferencePage(TimestampMixin, Base):
    __tablename__ = "reference_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_id: Mapped[int] = mapped_column(Integer, ForeignKey("bibliographic_references.id", ondelete="CASCADE"), nullable=False, index=True)
    pdf_page_index: Mapped[int] = mapped_column(Integer, nullable=False)
    printed_page_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    reference: Mapped["BibliographicReference"] = relationship(back_populates="pages")
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="page", cascade="all, delete-orphan", passive_deletes=True)

    __table_args__ = (
        UniqueConstraint("reference_id", "pdf_page_index", name="uq_page_reference_index"),
    )

# =========================================================
# 7. KNOWLEDGE CHUNK
# =========================================================
class KnowledgeChunk(TimestampMixin, Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_id: Mapped[int] = mapped_column(Integer, ForeignKey("bibliographic_references.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[int] = mapped_column(Integer, ForeignKey("reference_pages.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_type: Mapped[str] = mapped_column(String(20), nullable=False, default="body", index=True)

    reference: Mapped["BibliographicReference"] = relationship(back_populates="chunks")
    page: Mapped["ReferencePage"] = relationship(back_populates="chunks")

    __table_args__ = (
        UniqueConstraint("page_id", "chunk_index", name="uq_chunk_page_index"),
    )

# =========================================================
# 8. PETROGRAPHIC ANALYSIS
# =========================================================
class PetrographicAnalysis(TimestampMixin, Base):
    __tablename__ = "petrographic_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    sample_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("samples.id", ondelete="SET NULL"), nullable=True, index=True)
    image_set_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_image_sets.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    sample: Mapped[Optional["Sample"]] = relationship("Sample")
    image_set: Mapped["PetrographicImageSet"] = relationship("PetrographicImageSet")
    analysis_images: Mapped[list["AnalysisImage"]] = relationship("AnalysisImage", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True, order_by="AnalysisImage.display_order")
    components: Mapped[list["IdentifiedComponent"]] = relationship("IdentifiedComponent", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True)
    texture: Mapped[Optional["TextureObservation"]] = relationship("TextureObservation", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True, uselist=False)
    classification: Mapped[Optional["RockClassification"]] = relationship("RockClassification", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True, uselist=False)
    depositional_interpretation: Mapped[Optional["DepositionalInterpretation"]] = relationship("DepositionalInterpretation", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True, uselist=False)

    __table_args__ = (
        CheckConstraint("status IN ('draft', 'in_progress', 'completed', 'validated', 'archived')", name="ck_analysis_status"),
    )

# =========================================================
# 9. ANALYSIS IMAGE
# =========================================================
class AnalysisImage(TimestampMixin, Base):
    __tablename__ = "analysis_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    image_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_images.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="supporting")
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    analysis: Mapped["PetrographicAnalysis"] = relationship(back_populates="analysis_images")
    image: Mapped["PetrographicImage"] = relationship("PetrographicImage")

    __table_args__ = (
        UniqueConstraint("analysis_id", "image_id", name="uq_analysis_image_pair"),
    )

# =========================================================
# 10. REFERENCE IMAGE
# =========================================================
class ReferenceImage(TimestampMixin, Base):
    __tablename__ = "reference_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_id: Mapped[int] = mapped_column(Integer, ForeignKey("bibliographic_references.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("reference_pages.id", ondelete="SET NULL"), nullable=True, index=True)
    figure_label: Mapped[str] = mapped_column(String(50), nullable=False)
    image_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    caption_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_method: Mapped[str] = mapped_column(String(20), nullable=False, default="auto")
    mode: Mapped[str | None] = mapped_column(String(10), nullable=True)
    rock_family: Mapped[str | None] = mapped_column(String(50), nullable=True)
    components: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification: Mapped[str | None] = mapped_column(String(100), nullable=True)
    environment: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_annotated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    reference: Mapped["BibliographicReference"] = relationship("BibliographicReference")
    page: Mapped[Optional["ReferencePage"]] = relationship("ReferencePage")

# =========================================================
# 11. IDENTIFIED COMPONENT
# =========================================================
class IdentifiedComponent(TimestampMixin, Base):
    __tablename__ = "identified_components"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="Mineral")
    percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    analysis: Mapped["PetrographicAnalysis"] = relationship(back_populates="components")

# =========================================================
# 12. TEXTURE OBSERVATION
# =========================================================
class TextureObservation(TimestampMixin, Base):
    __tablename__ = "texture_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_analyses.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    grain_size_desc: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sorting: Mapped[str | None] = mapped_column(String(50), nullable=True)
    roundness: Mapped[str | None] = mapped_column(String(50), nullable=True)
    matrix_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    cement_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    porosity_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    analysis: Mapped["PetrographicAnalysis"] = relationship(back_populates="texture")

# =========================================================
# 13. ROCK CLASSIFICATION
# =========================================================
class RockClassification(TimestampMixin, Base):
    __tablename__ = "rock_classifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_analyses.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    rock_family: Mapped[str | None] = mapped_column(String(60), nullable=True)
    wentworth_class: Mapped[str | None] = mapped_column(String(60), nullable=True)
    folk_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    dott_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    dunham_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    embry_klovan_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    folk_carbonate_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    schmid_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    evaporite_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    final_name: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    final_scheme: Mapped[str | None] = mapped_column(String(50), nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    validated_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_validated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    analysis: Mapped["PetrographicAnalysis"] = relationship(back_populates="classification")

# =========================================================
# 14. CLASSIFICATION SCHEME
# =========================================================
class ClassificationScheme(TimestampMixin, Base):
    __tablename__ = "classification_schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    engine_key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    parent_scheme_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("classification_schemes.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    criteria: Mapped[list["ClassificationCriterion"]] = relationship(back_populates="scheme", cascade="all, delete-orphan", passive_deletes=True)

# =========================================================
# 15. CLASSIFICATION CRITERION
# =========================================================
class ClassificationCriterion(TimestampMixin, Base):
    __tablename__ = "classification_criteria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scheme_id: Mapped[int] = mapped_column(Integer, ForeignKey("classification_schemes.id", ondelete="CASCADE"), nullable=False, index=True)
    criterion_key: Mapped[str] = mapped_column(String(60), nullable=False)
    criterion_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    scheme: Mapped["ClassificationScheme"] = relationship(back_populates="criteria")

# =========================================================
# 16. DEPOSITIONAL ENVIRONMENT
# =========================================================
class DepositionalEnvironment(TimestampMixin, Base):
    __tablename__ = "depositional_environments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subcategory: Mapped[str | None] = mapped_column(String(60), nullable=True)
    energy_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("depositional_environments.id", ondelete="SET NULL"), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

# =========================================================
# 17. DEPOSITIONAL INTERPRETATION
# =========================================================
class DepositionalInterpretation(TimestampMixin, Base):
    __tablename__ = "depositional_interpretations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(Integer, ForeignKey("petrographic_analyses.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    primary_environment_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("depositional_environments.id", ondelete="SET NULL"), nullable=True, index=True)
    evidence_strength: Mapped[str] = mapped_column(String(30), nullable=False, default="insufficient_evidence")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed", index=True)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    diagnostic_features: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    validated_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    analysis: Mapped["PetrographicAnalysis"] = relationship(back_populates="depositional_interpretation")
    primary_environment: Mapped[Optional["DepositionalEnvironment"]] = relationship("DepositionalEnvironment")
    evidence: Mapped[list["InterpretationEvidence"]] = relationship("InterpretationEvidence", back_populates="interpretation", cascade="all, delete-orphan", passive_deletes=True)
    alternatives: Mapped[list["InterpretationAlternative"]] = relationship("InterpretationAlternative", back_populates="interpretation", cascade="all, delete-orphan", passive_deletes=True)

# =========================================================
# 18. INTERPRETATION EVIDENCE
# =========================================================
class InterpretationEvidence(TimestampMixin, Base):
    __tablename__ = "interpretation_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interpretation_id: Mapped[int] = mapped_column(Integer, ForeignKey("depositional_interpretations.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("knowledge_chunks.id", ondelete="SET NULL"), nullable=True, index=True)
    reference_id: Mapped[int] = mapped_column(Integer, ForeignKey("bibliographic_references.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("reference_pages.id", ondelete="SET NULL"), nullable=True)
    passage_text: Mapped[str] = mapped_column(Text, nullable=False)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    contribution: Mapped[str] = mapped_column(String(15), nullable=False, default="supporting")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    interpretation: Mapped["DepositionalInterpretation"] = relationship(back_populates="evidence")
    reference: Mapped["BibliographicReference"] = relationship("BibliographicReference")
    page: Mapped[Optional["ReferencePage"]] = relationship("ReferencePage")
    chunk: Mapped[Optional["KnowledgeChunk"]] = relationship("KnowledgeChunk")

# =========================================================
# 19. INTERPRETATION ALTERNATIVE
# =========================================================
class InterpretationAlternative(TimestampMixin, Base):
    __tablename__ = "interpretation_alternatives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interpretation_id: Mapped[int] = mapped_column(Integer, ForeignKey("depositional_interpretations.id", ondelete="CASCADE"), nullable=False, index=True)
    environment_id: Mapped[int] = mapped_column(Integer, ForeignKey("depositional_environments.id", ondelete="CASCADE"), nullable=False, index=True)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_strength: Mapped[str] = mapped_column(String(30), nullable=False, default="insufficient_evidence")
    is_dismissed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dismissal_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    interpretation: Mapped["DepositionalInterpretation"] = relationship(back_populates="alternatives")
    environment: Mapped["DepositionalEnvironment"] = relationship("DepositionalEnvironment")

# =========================================================
# 20. LITHOLOGY TYPE
# =========================================================
class LithologyType(TimestampMixin, Base):
    __tablename__ = "lithology_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="Other")
    symbol: Mapped[str | None] = mapped_column(String(20), nullable=True)
    color_hex: Mapped[str | None] = mapped_column(String(9), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

# =========================================================
# 21. SEDIMENTARY STRUCTURE
# =========================================================
class SedimentaryStructure(TimestampMixin, Base):
    __tablename__ = "sedimentary_structures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="Other")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

# =========================================================
# 22. MEASURED SECTION
# =========================================================
class MeasuredSection(TimestampMixin, Base):
    __tablename__ = "measured_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    formation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    location_name: Mapped[str | None] = mapped_column(String(250), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    stratigraphic_age: Mapped[str | None] = mapped_column(String(150), nullable=True)
    thickness_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    measurement_unit: Mapped[str] = mapped_column(String(10), nullable=False, default="m")
    datum_description: Mapped[str | None] = mapped_column(String(250), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    geologist: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    log_offsets: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped[Optional["Project"]] = relationship("Project", back_populates="sections")
    beds: Mapped[list["SectionBed"]] = relationship("SectionBed", back_populates="section", cascade="all, delete-orphan", passive_deletes=True, order_by="SectionBed.display_order, SectionBed.base_height_m")
    observations: Mapped[list["SectionObservation"]] = relationship("SectionObservation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    samples: Mapped[list["SectionSample"]] = relationship("SectionSample", back_populates="section", cascade="all, delete-orphan", passive_deletes=True, order_by="SectionSample.height_m")
    images: Mapped[list["SectionImage"]] = relationship("SectionImage", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    facies: Mapped[list["FaciesAssociation"]] = relationship("FaciesAssociation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    trends: Mapped[list["StratigraphicTrend"]] = relationship("StratigraphicTrend", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    interpretations: Mapped[list["StratigraphicInterpretation"]] = relationship("StratigraphicInterpretation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)

# =========================================================
# 23. SECTION BED
# =========================================================
class SectionBed(TimestampMixin, Base):
    __tablename__ = "section_beds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    bed_number: Mapped[int] = mapped_column(Integer, nullable=False)
    base_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    top_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    lithology_type_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("lithology_types.id", ondelete="SET NULL"), nullable=True, index=True)
    lithology_free: Mapped[str | None] = mapped_column(String(150), nullable=True)
    grain_size: Mapped[str | None] = mapped_column(String(60), nullable=True)
    color: Mapped[str | None] = mapped_column(String(60), nullable=True)
    
    contact_type: Mapped[str] = mapped_column(String(20), nullable=False, default="solid")
    systems_tract: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sea_level_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    geological_age: Mapped[str | None] = mapped_column(String(100), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    section: Mapped["MeasuredSection"] = relationship(back_populates="beds")
    lithology_type: Mapped[Optional["LithologyType"]] = relationship("LithologyType")
    observations: Mapped[list["SectionObservation"]] = relationship("SectionObservation", back_populates="bed")

# =========================================================
# 24. LITHOLOGY INTERVAL
# =========================================================
class LithologyInterval(TimestampMixin, Base):
    __tablename__ = "lithology_intervals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    base_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    top_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    lithology_type_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("lithology_types.id", ondelete="SET NULL"), nullable=True, index=True)
    grain_size: Mapped[str | None] = mapped_column(String(60), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

# =========================================================
# 25. SECTION OBSERVATION
# =========================================================
class SectionObservation(TimestampMixin, Base):
    __tablename__ = "section_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    bed_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("section_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    observation_type: Mapped[str] = mapped_column(String(30), nullable=False, default="other")
    sedimentary_structure_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("sedimentary_structures.id", ondelete="SET NULL"), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    section: Mapped["MeasuredSection"] = relationship(back_populates="observations")
    bed: Mapped[Optional["SectionBed"]] = relationship(back_populates="observations")
    structure: Mapped[Optional["SedimentaryStructure"]] = relationship("SedimentaryStructure")

# =========================================================
# 26. SECTION SAMPLE
# =========================================================
class SectionSample(TimestampMixin, Base):
    __tablename__ = "section_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    sample_id: Mapped[int] = mapped_column(Integer, ForeignKey("samples.id", ondelete="CASCADE"), nullable=False, index=True)
    
    bed_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("section_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    
    height_m: Mapped[float] = mapped_column(Float, nullable=False)
    geological_age: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    section: Mapped["MeasuredSection"] = relationship(back_populates="samples")
    sample: Mapped["Sample"] = relationship(back_populates="section_placements")
    bed: Mapped[Optional["SectionBed"]] = relationship("SectionBed")

    __table_args__ = (
        UniqueConstraint("sample_id", name="uq_section_sample_one_position"),
    )

# =========================================================
# 27. SECTION IMAGE
# =========================================================
class SectionImage(TimestampMixin, Base):
    __tablename__ = "section_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    section: Mapped["MeasuredSection"] = relationship(back_populates="images")

# =========================================================
# 28. FACIES ASSOCIATION
# =========================================================
class FaciesAssociation(TimestampMixin, Base):
    __tablename__ = "facies_associations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    top_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    facies_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    section: Mapped["MeasuredSection"] = relationship(back_populates="facies")

# =========================================================
# 29. STRATIGRAPHIC TREND
# =========================================================
class StratigraphicTrend(TimestampMixin, Base):
    __tablename__ = "stratigraphic_trends"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    trend_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    base_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    top_height_m: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="moderate")
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    section: Mapped["MeasuredSection"] = relationship(back_populates="trends")

# =========================================================
# 30. STRATIGRAPHIC INTERPRETATION
# =========================================================
class StratigraphicInterpretation(TimestampMixin, Base):
    __tablename__ = "stratigraphic_interpretations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section_id: Mapped[int] = mapped_column(Integer, ForeignKey("measured_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    interpretation_type: Mapped[str] = mapped_column(String(40), nullable=False, default="depositional_evolution")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed", index=True)
    user_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    validated_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    section: Mapped["MeasuredSection"] = relationship(back_populates="interpretations")