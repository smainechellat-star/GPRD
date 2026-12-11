"""
GPRD - Repository for PetrographicImage.

Database access only. No file operations here.
File save/delete belongs to services/image_service.py.
"""

from typing import Optional

from sqlalchemy.orm import Session

from database.models import PetrographicImage


class ImageRepository:
    """CRUD operations for PetrographicImage."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- create ----------

    def create(
        self,
        *,
        image_set_id: int,
        polarization: str,
        image_path: str,
        original_filename: Optional[str] = None,
        magnification: Optional[str] = None,
        scale_bar: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        notes: Optional[str] = None,
        source_credit: Optional[str] = None,
        license_info: Optional[str] = None,
    ) -> PetrographicImage:
        image = PetrographicImage(
            image_set_id=image_set_id,
            polarization=polarization,
            image_path=image_path,
            original_filename=original_filename,
            magnification=magnification,
            scale_bar=scale_bar,
            width=width,
            height=height,
            notes=notes,
            source_credit=source_credit,
            license_info=license_info,
        )
        self.session.add(image)
        self.session.commit()
        self.session.refresh(image)
        return image

    # ---------- read ----------

    def get_by_id(self, image_id: int) -> Optional[PetrographicImage]:
        return (
            self.session.query(PetrographicImage)
            .filter(PetrographicImage.id == image_id)
            .first()
        )

    def get_by_set(self, image_set_id: int) -> list[PetrographicImage]:
        return (
            self.session.query(PetrographicImage)
            .filter(PetrographicImage.image_set_id == image_set_id)
            .order_by(PetrographicImage.id.asc())
            .all()
        )

    def get_by_set_and_polarization(
        self,
        image_set_id: int,
        polarization: str,
    ) -> list[PetrographicImage]:
        return (
            self.session.query(PetrographicImage)
            .filter(
                PetrographicImage.image_set_id == image_set_id,
                PetrographicImage.polarization == polarization,
            )
            .order_by(PetrographicImage.id.asc())
            .all()
        )

    # ---------- update ----------

    def update_calibration(
        self,
        image_id: int,
        microns_per_pixel: float,
        calibration_reference_px: float,
    ) -> Optional[PetrographicImage]:
        """
        Save the scale calibration for a single image.

        microns_per_pixel      : real-world microns per image pixel
        calibration_reference_px: length in pixels of the drawn line
        """
        image = self.get_by_id(image_id)
        if image is None:
            return None

        image.microns_per_pixel = float(microns_per_pixel)
        image.calibration_reference_px = float(calibration_reference_px)

        self.session.commit()
        self.session.refresh(image)
        return image

    def clear_calibration(
        self,
        image_id: int,
    ) -> Optional[PetrographicImage]:
        """Remove the scale calibration from a single image."""
        image = self.get_by_id(image_id)
        if image is None:
            return None

        image.microns_per_pixel = None
        image.calibration_reference_px = None

        self.session.commit()
        self.session.refresh(image)
        return image

    # ---------- delete ----------

    def delete(self, image_id: int) -> bool:
        image = self.get_by_id(image_id)
        if image is None:
            return False
        self.session.delete(image)
        self.session.commit()
        return True

    # ---------- helpers ----------

    def count_by_set(self, image_set_id: int) -> int:
        return (
            self.session.query(PetrographicImage)
            .filter(PetrographicImage.image_set_id == image_set_id)
            .count()
        )

    def has_xpl(self, image_set_id: int) -> bool:
        return (
            self.session.query(PetrographicImage)
            .filter(
                PetrographicImage.image_set_id == image_set_id,
                PetrographicImage.polarization == "XPL",
            )
            .first()
            is not None
        )

    def has_ppl(self, image_set_id: int) -> bool:
        return (
            self.session.query(PetrographicImage)
            .filter(
                PetrographicImage.image_set_id == image_set_id,
                PetrographicImage.polarization == "PPL",
            )
            .first()
            is not None
        )