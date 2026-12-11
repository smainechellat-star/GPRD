"""Persistence operations for PetrographicAnalysis and AnalysisImage."""
from typing import Optional
from sqlalchemy.orm import Session
from database.models import PetrographicAnalysis, AnalysisImage

ANALYSIS_CODE_PREFIX = "GPRD-AN-"

class AnalysisRepository:
    def __init__(self, session: Session):
        self.session = session

    def next_analysis_code(self) -> str:
        rows = (
            self.session.query(PetrographicAnalysis.analysis_code)
            .filter(PetrographicAnalysis.analysis_code.like(f"{ANALYSIS_CODE_PREFIX}%"))
            .all()
        )
        max_number = 0
        for (code,) in rows:
            suffix = code[len(ANALYSIS_CODE_PREFIX):]
            if suffix.isdigit():
                n = int(suffix)
                if n > max_number:
                    max_number = n
        return f"{ANALYSIS_CODE_PREFIX}{max_number + 1:04d}"

    def create(
        self,
        *,
        sample_id: Optional[int],
        image_set_id: int,
        notes: Optional[str] = None,
    ) -> PetrographicAnalysis:
        code = self.next_analysis_code()
        
        analysis = PetrographicAnalysis(
            analysis_code=code,
            sample_id=sample_id,
            image_set_id=image_set_id,
            status="draft",
            notes=notes,
        )
        self.session.add(analysis)
        self.session.commit()
        self.session.refresh(analysis)
        return analysis

    def get_all(self) -> list[PetrographicAnalysis]:
        return (
            self.session.query(PetrographicAnalysis)
            .order_by(PetrographicAnalysis.id.desc())
            .all()
        )

    def get_by_id(self, analysis_id: int) -> Optional[PetrographicAnalysis]:
        return (
            self.session.query(PetrographicAnalysis)
            .filter(PetrographicAnalysis.id == analysis_id)
            .first()
        )

    def delete(self, analysis_id: int) -> bool:
        analysis = self.get_by_id(analysis_id)
        if analysis is None:
            return False
        self.session.delete(analysis)
        self.session.commit()
        return True
