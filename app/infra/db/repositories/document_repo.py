"""Repository for claim document CRUD."""

from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.db.models import ClaimDocumentORM

logger = structlog.get_logger(__name__)


class DocumentRepository:
    """Data-access layer for the ``claim_documents`` table."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with an injected async session."""
        self._session = session

    async def create(self, doc: ClaimDocumentORM) -> ClaimDocumentORM:
        """Persist a new document row."""
        self._session.add(doc)
        await self._session.flush()
        logger.info("document.created", doc_id=str(doc.id), claim_id=str(doc.claim_id))
        return doc

    async def list_for_claim(self, claim_id: UUID) -> list[ClaimDocumentORM]:
        """Return all documents for a claim, ordered by creation time."""
        result = await self._session.execute(
            select(ClaimDocumentORM)
            .where(ClaimDocumentORM.claim_id == claim_id)
            .order_by(ClaimDocumentORM.created_at.asc())
        )
        return list(result.scalars().all())

    async def update_ocr_status(
        self, doc_id: UUID, ocr_status: str, extracted_fields: dict
    ) -> None:
        """Update OCR status and extracted fields for a single document."""
        await self._session.execute(
            update(ClaimDocumentORM)
            .where(ClaimDocumentORM.id == doc_id)
            .values(ocr_status=ocr_status, extracted_fields=extracted_fields)
        )
        logger.info("document.ocr_updated", doc_id=str(doc_id), ocr_status=ocr_status)

    async def bulk_update_ocr_status(
        self, doc_ids: list[UUID], ocr_status: str
    ) -> None:
        """Bulk-update OCR status for a list of document IDs."""
        for doc_id in doc_ids:
            await self._session.execute(
                update(ClaimDocumentORM)
                .where(ClaimDocumentORM.id == doc_id)
                .values(ocr_status=ocr_status)
            )
