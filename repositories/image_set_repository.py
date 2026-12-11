"""
GPRD - Repository for PetrographicImageSet.

Database access only. No business rules here.
"""

from typing import Optional

from sqlalchemy.orm import Session

from database.models import PetrographicImageSet


IMAGE_SET_CODE_PREFIX = "GPRD-IMG-"


class ImageSetRepository:
    """CRUD operations for PetrographicImageSet."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        *,
        sample_id: Optional[int] = None,
        source_type: Optional[str] = None,
        reference: Optional[str] = None,
        description: Optional[str] = None,
        image_set_code: Optional[str] = None,
    ) -> PetrographicImageSet:
        if image_set_code is None:
            image_set_code = self.next_image_set_code()

        image_set = PetrographicImageSet(
            image_set_code=image_set_code,
            sample_id=sample_id,
            source_type=source_type,
            reference=reference,
            description=description,
        )
        self.session.add(image_set)
        self.session.commit()
        self.session.refresh(image_set)
        return image_set

    def get_by_id(self, set_id: int) -> Optional[PetrographicImageSet]:
        return (
            self.session.query(PetrographicImageSet)
            .filter(PetrographicImageSet.id == set_id)
            .first()
        )

    def get_by_code(self, code: str) -> Optional[PetrographicImageSet]:
        return (
            self.session.query(PetrographicImageSet)
            .filter(PetrographicImageSet.image_set_code == code)
            .first()
        )

    def get_all(self) -> list[PetrographicImageSet]:
        return (
            self.session.query(PetrographicImageSet)
            .order_by(PetrographicImageSet.id.desc())
            .all()
        )

    def get_by_sample(self, sample_id: int) -> list[PetrographicImageSet]:
        return (
            self.session.query(PetrographicImageSet)
            .filter(PetrographicImageSet.sample_id == sample_id)
            .order_by(PetrographicImageSet.id.desc())
            .all()
        )

    def get_unlinked(self) -> list[PetrographicImageSet]:
        return (
            self.session.query(PetrographicImageSet)
            .filter(PetrographicImageSet.sample_id.is_(None))
            .order_by(PetrographicImageSet.id.desc())
            .all()
        )

    def update(self, set_id: int, **fields) -> Optional[PetrographicImageSet]:
        image_set = self.get_by_id(set_id)
        if image_set is None:
            return None

        allowed = {"sample_id", "source_type", "reference", "description"}
        for key, value in fields.items():
            if key in allowed:
                setattr(image_set, key, value)

        self.session.commit()
        self.session.refresh(image_set)
        return image_set

    def link_to_sample(
        self,
        set_id: int,
        sample_id: Optional[int],
    ) -> Optional[PetrographicImageSet]:
        return self.update(set_id, sample_id=sample_id)

    def delete(self, set_id: int) -> bool:
        image_set = self.get_by_id(set_id)
        if image_set is None:
            return False
        self.session.delete(image_set)
        self.session.commit()
        return True

    def count(self) -> int:
        return self.session.query(PetrographicImageSet).count()

    def next_image_set_code(self) -> str:
        rows = (
            self.session.query(PetrographicImageSet.image_set_code)
            .filter(
                PetrographicImageSet.image_set_code.like(
                    f"{IMAGE_SET_CODE_PREFIX}%"
                )
            )
            .all()
        )

        max_number = 0
        for (code,) in rows:
            suffix = code[len(IMAGE_SET_CODE_PREFIX):]
            if suffix.isdigit():
                n = int(suffix)
                if n > max_number:
                    max_number = n

        return f"{IMAGE_SET_CODE_PREFIX}{max_number + 1:04d}"