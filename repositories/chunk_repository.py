"""
GPRD - Repository for KnowledgeChunk.

Database access only. No text splitting here.
Chunking belongs to services/reference_service.py.
"""

from typing import Optional

from sqlalchemy.orm import Session

from database.models import KnowledgeChunk


class ChunkRepository:
    """CRUD operations for KnowledgeChunk."""

    def __init__(self, session: Session):
        self.session = session

    # ---------- create ----------

    def create(
        self,
        *,
        reference_id: int,
        page_id: int,
        chunk_index: int,
        text: str,
    ) -> KnowledgeChunk:
        text = text or ""
        chunk = KnowledgeChunk(
            reference_id=reference_id,
            page_id=page_id,
            chunk_index=chunk_index,
            text=text,
            char_count=len(text),
        )
        self.session.add(chunk)
        self.session.commit()
        self.session.refresh(chunk)
        return chunk

    def create_bulk(
        self,
        *,
        reference_id: int,
        page_id: int,
        chunks: list[str],
    ) -> list[KnowledgeChunk]:
        """
        Insert all chunks of one page in one transaction.

        chunk_index is assigned sequentially starting from 0.
        """
        objs: list[KnowledgeChunk] = []
        for i, text in enumerate(chunks):
            text = text or ""
            objs.append(
                KnowledgeChunk(
                    reference_id=reference_id,
                    page_id=page_id,
                    chunk_index=i,
                    text=text,
                    char_count=len(text),
                )
            )
        self.session.add_all(objs)
        self.session.commit()
        for o in objs:
            self.session.refresh(o)
        return objs

    # ---------- read ----------

    def get_by_id(self, chunk_id: int) -> Optional[KnowledgeChunk]:
        return (
            self.session.query(KnowledgeChunk)
            .filter(KnowledgeChunk.id == chunk_id)
            .first()
        )

    def get_by_page(self, page_id: int) -> list[KnowledgeChunk]:
        return (
            self.session.query(KnowledgeChunk)
            .filter(KnowledgeChunk.page_id == page_id)
            .order_by(KnowledgeChunk.chunk_index.asc())
            .all()
        )

    def get_by_reference(
        self, reference_id: int
    ) -> list[KnowledgeChunk]:
        return (
            self.session.query(KnowledgeChunk)
            .filter(KnowledgeChunk.reference_id == reference_id)
            .order_by(
                KnowledgeChunk.page_id.asc(),
                KnowledgeChunk.chunk_index.asc(),
            )
            .all()
        )

    # ---------- delete ----------

    def delete(self, chunk_id: int) -> bool:
        chunk = self.get_by_id(chunk_id)
        if chunk is None:
            return False
        self.session.delete(chunk)
        self.session.commit()
        return True

    def delete_by_page(self, page_id: int) -> int:
        chunks = self.get_by_page(page_id)
        for c in chunks:
            self.session.delete(c)
        self.session.commit()
        return len(chunks)

    def delete_by_reference(self, reference_id: int) -> int:
        chunks = self.get_by_reference(reference_id)
        for c in chunks:
            self.session.delete(c)
        self.session.commit()
        return len(chunks)

    # ---------- helpers ----------

    def count_by_reference(self, reference_id: int) -> int:
        return (
            self.session.query(KnowledgeChunk)
            .filter(KnowledgeChunk.reference_id == reference_id)
            .count()
        )

    def count_by_page(self, page_id: int) -> int:
        return (
            self.session.query(KnowledgeChunk)
            .filter(KnowledgeChunk.page_id == page_id)
            .count()
        )