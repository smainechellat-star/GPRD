"""
GPRD - Geological sample repository.

Handles database operations for geological samples.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Sample


class SampleRepository:
    """Database access layer for geological samples."""

    def __init__(self, session: Session):
        self.session = session

    def create(self, sample: Sample) -> Sample:
        """Add a geological sample to the database."""

        self.session.add(sample)
        self.session.flush()

        return sample

    def get_by_id(self, sample_id: int) -> Sample | None:
        """Retrieve a sample by its database ID."""

        statement = select(Sample).where(
            Sample.id == sample_id
        )

        return self.session.scalar(statement)

    def get_by_code(
        self,
        project_id: int,
        sample_code: str,
    ) -> Sample | None:
        """Retrieve a sample within a specific project."""

        statement = select(Sample).where(
            Sample.project_id == project_id,
            Sample.sample_code == sample_code,
        )

        return self.session.scalar(statement)

    def get_by_project(self, project_id: int) -> list[Sample]:
        """Retrieve all samples belonging to a project."""

        statement = (
            select(Sample)
            .where(Sample.project_id == project_id)
            .order_by(Sample.sample_code)
        )

        return list(self.session.scalars(statement).all())

    def get_all(self) -> list[Sample]:
        """Retrieve all geological samples."""

        statement = select(Sample).order_by(Sample.sample_code)

        return list(self.session.scalars(statement).all())

    def search(self, keyword: str) -> list[Sample]:
        """Search samples by code, locality, formation or lithology."""

        pattern = f"%{keyword.strip()}%"

        statement = (
            select(Sample)
            .where(
                (Sample.sample_code.ilike(pattern))
                | (Sample.locality.ilike(pattern))
                | (Sample.formation.ilike(pattern))
                | (Sample.lithology.ilike(pattern))
            )
            .order_by(Sample.sample_code)
        )

        return list(self.session.scalars(statement).all())

    def update(self, sample: Sample) -> Sample:
        """Update an existing geological sample."""

        self.session.flush()

        return sample

    def delete(self, sample: Sample) -> None:
        """Delete a geological sample."""

        self.session.delete(sample)
        self.session.flush()

    def count(self) -> int:
        """Return the total number of geological samples."""

        statement = select(Sample.id)

        return len(self.session.scalars(statement).all())