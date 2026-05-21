"""DocumentService: orchestrates document upload to S3 and DB record creation."""

from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import DocumentUploadError
from app.infra.db.models import ClaimDocumentORM
from app.infra.db.repositories.document_repo import DocumentRepository
from app.infra.s3 import S3Client

logger = structlog.get_logger(__name__)


class DocumentService:
    """Handles document uploads, storage, and retrieval for claims."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with injected async session."""
        self._repo = DocumentRepository(session)
        self._s3 = S3Client()
        self._session = session

    async def upload_document(
        self,
        claim_id: UUID,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        doc_type: str,
    ) -> ClaimDocumentORM:
        """Upload a document to S3 and create a DB record.

        Args:
            claim_id: UUID of the parent claim.
            file_bytes: Raw file content.
            file_name: Original filename.
            mime_type: MIME type of the file.
            doc_type: Document type label (e.g. DISCHARGE_SUMMARY, INVOICE).

        Returns:
            Persisted ClaimDocumentORM with s3_key set.

        Raises:
            DocumentUploadError: If the S3 upload or DB persist fails.
        """
        try:
            s3_key = await self._s3.upload(claim_id, file_name, file_bytes, mime_type)
        except Exception as exc:
            raise DocumentUploadError(
                f"S3 upload failed for claim {claim_id}: {exc}"
            ) from exc

        doc = ClaimDocumentORM(
            claim_id=claim_id,
            doc_type=doc_type,
            s3_key=s3_key,
            file_name=file_name,
            mime_type=mime_type,
            ocr_status="PENDING",
        )
        async with self._session.begin():
            created = await self._repo.create(doc)

        logger.info(
            "document_service.uploaded",
            claim_id=str(claim_id),
            doc_id=str(created.id),
            s3_key=s3_key,
        )
        return created

    async def list_documents(self, claim_id: UUID) -> list[ClaimDocumentORM]:
        """List all documents for a claim.

        Args:
            claim_id: UUID of the parent claim.

        Returns:
            List of ClaimDocumentORM records.
        """
        return await self._repo.list_by_claim(claim_id)

    async def get_presigned_url(self, claim_id: UUID, document_id: UUID) -> str:
        """Generate a pre-signed S3 URL for document download (valid 15 minutes).

        Args:
            claim_id: UUID of the parent claim (access validation).
            document_id: UUID of the document.

        Returns:
            Pre-signed S3 URL.

        Raises:
            DocumentUploadError: If the document does not belong to the claim.
        """
        doc = await self._repo.get_by_id(document_id)
        if str(doc.claim_id) != str(claim_id):
            raise DocumentUploadError(
                f"Document {document_id} does not belong to claim {claim_id}."
            )
        return await self._s3.presign_url(doc.s3_key, expiry_seconds=900)
