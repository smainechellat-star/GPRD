"""
GPRD - Repository for BibliographicReference and ReferencePage.

Database access only. No PDF handling, no file I/O, no business rules.
Those belong to services/reference_service.py and services/pdf_extractor.py.
"""

from typing import Optional

from sqlalchemy.orm import Session

from database.models import (
    BibliographicReference,
    ReferencePage,
    ReferenceImage,
)


REF_CODE_PREFIX = "REF-"


# =========================================================
# 1. REFERENCE REPOSITORY
# =========================================================

class ReferenceRepository:
    """CRUD operations for BibliographicReference."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        *,
        title: str,
        library_folder: str,
        source_type: str = "Book",
        language: str = "en",
        authors: Optional[str] = None,
        year: Optional[int] = None,
        publisher: Optional[str] = None,
        edition: Optional[str] = None,
        journal_name: Optional[str] = None,
        volume: Optional[str] = None,
        issue: Optional[str] = None,
        page_range: Optional[str] = None,
        isbn: Optional[str] = None,
        issn: Optional[str] = None,
        doi: Optional[str] = None,
        url: Optional[str] = None,
        access_date: Optional[str] = None,
        metadata_verified: bool = False,
        original_filename: Optional[str] = None,
        page_count: Optional[int] = None,
        notes: Optional[str] = None,
        ref_code: Optional[str] = None,
        is_active: bool = True,
    ) -> BibliographicReference:
        if ref_code is None:
            ref_code = self.next_ref_code()

        ref = BibliographicReference(
            ref_code=ref_code,
            title=title,
            authors=authors,
            year=year,
            publisher=publisher,
            edition=edition,
            journal_name=journal_name,
            volume=volume,
            issue=issue,
            page_range=page_range,
            isbn=isbn,
            issn=issn,
            doi=doi,
            url=url,
            access_date=access_date,
            metadata_verified=metadata_verified,
            source_type=source_type,
            language=language,
            library_folder=library_folder,
            original_filename=original_filename,
            page_count=page_count,
            is_active=is_active,
            notes=notes,
        )
        self.session.add(ref)
        self.session.commit()
        self.session.refresh(ref)
        return ref

    def get_by_id(self, ref_id: int) -> Optional[BibliographicReference]:
        return (
            self.session.query(BibliographicReference)
            .filter(BibliographicReference.id == ref_id)
            .first()
        )

    def get_by_code(self, code: str) -> Optional[BibliographicReference]:
        return (
            self.session.query(BibliographicReference)
            .filter(BibliographicReference.ref_code == code)
            .first()
        )

    def get_all(self, only_active: bool = False) -> list[BibliographicReference]:
        query = self.session.query(BibliographicReference)
        if only_active:
            query = query.filter(BibliographicReference.is_active.is_(True))
        return query.order_by(BibliographicReference.id.desc()).all()

    def get_active(self) -> list[BibliographicReference]:
        return self.get_all(only_active=True)

    def filter(
        self,
        *,
        only_active: bool = False,
        language: Optional[str] = None,
        source_type: Optional[str] = None,
    ) -> list[BibliographicReference]:
        query = self.session.query(BibliographicReference)
        if only_active:
            query = query.filter(BibliographicReference.is_active.is_(True))
        if language:
            query = query.filter(BibliographicReference.language == language)
        if source_type:
            query = query.filter(BibliographicReference.source_type == source_type)
        return query.order_by(BibliographicReference.id.desc()).all()

    def update(
        self, ref_id: int, **fields
    ) -> Optional[BibliographicReference]:
        ref = self.get_by_id(ref_id)
        if ref is None:
            return None

        allowed = {
            "title", "authors", "year", "source_type", "language",
            "doi", "url", "original_filename", "page_count",
            "notes", "is_active", "publisher", "edition",
            "journal_name", "volume", "issue", "page_range",
            "isbn", "issn", "access_date", "metadata_verified"
        }
        for key, value in fields.items():
            if key in allowed:
                setattr(ref, key, value)

        self.session.commit()
        self.session.refresh(ref)
        return ref

    def set_active(
        self, ref_id: int, active: bool
    ) -> Optional[BibliographicReference]:
        return self.update(ref_id, is_active=bool(active))

    def delete(self, ref_id: int) -> bool:
        ref = self.get_by_id(ref_id)
        if ref is None:
            return False
        self.session.delete(ref)
        self.session.commit()
        return True

    def count(self, only_active: bool = False) -> int:
        query = self.session.query(BibliographicReference)
        if only_active:
            query = query.filter(BibliographicReference.is_active.is_(True))
        return query.count()

    def next_ref_code(self) -> str:
        rows = (
            self.session.query(BibliographicReference.ref_code)
            .filter(
                BibliographicReference.ref_code.like(f"{REF_CODE_PREFIX}%")
            )
            .all()
        )
        max_number = 0
        for (code,) in rows:
            suffix = code[len(REF_CODE_PREFIX):]
            if suffix.isdigit():
                n = int(suffix)
                if n > max_number:
                    max_number = n
        return f"{REF_CODE_PREFIX}{max_number + 1:04d}"


# =========================================================
# 2. REFERENCE PAGE REPOSITORY
# =========================================================

class ReferencePageRepository:
    """CRUD operations for ReferencePage."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        *,
        reference_id: int,
        pdf_page_index: int,
        text: Optional[str] = None,
        printed_page_number: Optional[str] = None,
    ) -> ReferencePage:
        text = text or ""
        page = ReferencePage(
            reference_id=reference_id,
            pdf_page_index=pdf_page_index,
            printed_page_number=printed_page_number,
            text=text,
            char_count=len(text),
        )
        self.session.add(page)
        self.session.commit()
        self.session.refresh(page)
        return page

    def create_bulk(
        self,
        *,
        reference_id: int,
        pages: list[dict],
    ) -> list[ReferencePage]:
        objs: list[ReferencePage] = []
        for item in pages:
            text = item.get("text") or ""
            objs.append(
                ReferencePage(
                    reference_id=reference_id,
                    pdf_page_index=item["pdf_page_index"],
                    printed_page_number=item.get("printed_page_number"),
                    text=text,
                    char_count=len(text),
                )
            )
        self.session.add_all(objs)
        self.session.commit()
        for o in objs:
            self.session.refresh(o)
        return objs

    def get_by_id(self, page_id: int) -> Optional[ReferencePage]:
        return (
            self.session.query(ReferencePage)
            .filter(ReferencePage.id == page_id)
            .first()
        )

    def get_by_reference(
        self, reference_id: int
    ) -> list[ReferencePage]:
        return (
            self.session.query(ReferencePage)
            .filter(ReferencePage.reference_id == reference_id)
            .order_by(ReferencePage.pdf_page_index.asc())
            .all()
        )

    def get_by_reference_and_index(
        self, reference_id: int, pdf_page_index: int
    ) -> Optional[ReferencePage]:
        return (
            self.session.query(ReferencePage)
            .filter(
                ReferencePage.reference_id == reference_id,
                ReferencePage.pdf_page_index == pdf_page_index,
            )
            .first()
        )

    def update(
        self, page_id: int, **fields
    ) -> Optional[ReferencePage]:
        page = self.get_by_id(page_id)
        if page is None:
            return None

        allowed = {"text", "printed_page_number"}
        for key, value in fields.items():
            if key in allowed:
                setattr(page, key, value)

        page.char_count = len(page.text or "")

        self.session.commit()
        self.session.refresh(page)
        return page

    def delete(self, page_id: int) -> bool:
        page = self.get_by_id(page_id)
        if page is None:
            return False
        self.session.delete(page)
        self.session.commit()
        return True

    def delete_by_reference(self, reference_id: int) -> int:
        pages = self.get_by_reference(reference_id)
        for p in pages:
            self.session.delete(p)
        self.session.commit()
        return len(pages)

    def count_by_reference(self, reference_id: int) -> int:
        return (
            self.session.query(ReferencePage)
            .filter(ReferencePage.reference_id == reference_id)
            .count()
        )


# =========================================================
# 3. REFERENCE IMAGE REPOSITORY (Step 2C)
# =========================================================

class ReferenceImageRepository:
    """CRUD operations for ReferenceImage."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        *,
        reference_id: int,
        page_id: Optional[int] = None,
        figure_label: str,
        image_path: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        caption_text: Optional[str] = None,
        extraction_method: str = "auto",
    ) -> ReferenceImage:
        img = ReferenceImage(
            reference_id=reference_id,
            page_id=page_id,
            figure_label=figure_label,
            image_path=image_path,
            width=width,
            height=height,
            caption_text=caption_text,
            extraction_method=extraction_method,
        )
        self.session.add(img)
        self.session.commit()
        self.session.refresh(img)
        return img

    def get_by_id(self, img_id: int) -> Optional[ReferenceImage]:
        return (
            self.session.query(ReferenceImage)
            .filter(ReferenceImage.id == img_id)
            .first()
        )

    def get_by_reference(self, reference_id: int) -> list[ReferenceImage]:
        return (
            self.session.query(ReferenceImage)
            .filter(ReferenceImage.reference_id == reference_id)
            .order_by(ReferenceImage.display_order.asc(), ReferenceImage.id.asc())
            .all()
        )

    def update(self, img_id: int, **fields) -> Optional[ReferenceImage]:
        img = self.get_by_id(img_id)
        if img is None:
            return None
        allowed = {
            "mode", "rock_family", "components", "classification", 
            "environment", "notes", "is_annotated", "display_order"
        }
        for key, value in fields.items():
            if key in allowed:
                setattr(img, key, value)
        self.session.commit()
        self.session.refresh(img)
        return img

    def delete(self, img_id: int) -> bool:
        img = self.get_by_id(img_id)
        if img is None:
            return False
        self.session.delete(img)
        self.session.commit()
        return True

    def delete_by_reference(self, reference_id: int) -> int:
        imgs = self.get_by_reference(reference_id)
        for img in imgs:
            self.session.delete(img)
        self.session.commit()
        return len(imgs)