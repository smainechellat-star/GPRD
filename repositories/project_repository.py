"""
GPRD - Geological project repository.

Handles database operations for geological projects.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import Project


class ProjectRepository:
    """Database access layer for geological projects."""

    def __init__(self, session: Session):
        self.session = session

    def create(self, project: Project) -> Project:
        """Add a new project to the database."""

        self.session.add(project)
        self.session.flush()

        return project

    def get_by_id(self, project_id: int) -> Project | None:
        """Retrieve a project by its database ID."""

        statement = (
            select(Project)
            .options(selectinload(Project.samples))
            .where(Project.id == project_id)
        )

        return self.session.scalar(statement)

    def get_by_code(self, project_code: str) -> Project | None:
        """Retrieve a project using its unique project code."""

        statement = select(Project).where(
            Project.project_code == project_code
        )

        return self.session.scalar(statement)

    def get_all(self) -> list[Project]:
        """Retrieve all projects, ordered by name."""

        statement = select(Project).order_by(Project.name)

        return list(self.session.scalars(statement).all())

    def search(self, keyword: str) -> list[Project]:
        """Search projects by code, name or study area."""

        pattern = f"%{keyword.strip()}%"

        statement = (
            select(Project)
            .where(
                (Project.project_code.ilike(pattern))
                | (Project.name.ilike(pattern))
                | (Project.study_area.ilike(pattern))
            )
            .order_by(Project.name)
        )

        return list(self.session.scalars(statement).all())

    def update(self, project: Project) -> Project:
        """Update an existing project."""

        self.session.flush()

        return project

    def delete(self, project: Project) -> None:
        """Delete a project and its associated samples."""

        self.session.delete(project)
        self.session.flush()

    def count(self) -> int:
        """Return the total number of projects."""

        return len(self.get_all())