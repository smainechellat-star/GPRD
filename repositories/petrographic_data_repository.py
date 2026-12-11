"""Persistence operations for geological data (Components and Textures)."""
from typing import Optional
from sqlalchemy.orm import Session
from database.models import IdentifiedComponent, TextureObservation


class PetrographicDataRepository:
    def __init__(self, session: Session):
        self.session = session

    # --- Components ---
    def get_components(self, analysis_id: int) -> list[IdentifiedComponent]:
        return (
            self.session.query(IdentifiedComponent)
            .filter_by(analysis_id=analysis_id)
            .order_by(IdentifiedComponent.id.asc())
            .all()
        )

    def add_component(
        self, 
        analysis_id: int, 
        name: str, 
        category: str, 
        percentage: Optional[float] = None, 
        notes: Optional[str] = None,
        source: str = "manual"
    ) -> IdentifiedComponent:
        comp = IdentifiedComponent(
            analysis_id=analysis_id,
            name=name,
            category=category,
            percentage=percentage, # Can be None
            notes=notes,
            source=source
        )
        self.session.add(comp)
        self.session.commit()
        self.session.refresh(comp)
        return comp

    def update_component(
        self, 
        component_id: int, 
        name: str, 
        category: str, 
        percentage: Optional[float]
    ) -> bool:
        comp = self.session.query(IdentifiedComponent).get(component_id)
        if comp:
            comp.name = name
            comp.category = category
            comp.percentage = percentage
            self.session.commit()
            return True
        return False

    def delete_component(self, component_id: int) -> bool:
        comp = self.session.query(IdentifiedComponent).get(component_id)
        if comp:
            self.session.delete(comp)
            self.session.commit()
            return True
        return False

    def delete_components(self, component_ids: list[int]) -> int:
        """Delete multiple components at once."""
        if not component_ids:
            return 0
        deleted_count = (
            self.session.query(IdentifiedComponent)
            .filter(IdentifiedComponent.id.in_(component_ids))
            .delete(synchronize_session=False)
        )
        self.session.commit()
        return deleted_count

    # --- Texture ---
    def get_texture(self, analysis_id: int) -> Optional[TextureObservation]:
        return (
            self.session.query(TextureObservation)
            .filter_by(analysis_id=analysis_id)
            .first()
        )

    def save_texture(self, analysis_id: int, **fields) -> TextureObservation:
        tex = self.get_texture(analysis_id)
        if not tex:
            tex = TextureObservation(analysis_id=analysis_id)
            self.session.add(tex)
        
        for key, value in fields.items():
            if hasattr(tex, key):
                setattr(tex, key, value)
                
        self.session.commit()
        self.session.refresh(tex)
        return tex