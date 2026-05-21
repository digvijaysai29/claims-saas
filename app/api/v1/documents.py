"""Documents v1 API: upload and retrieve claim documents."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.api.deps import get_document_service, get_insurer_id
from app.exceptions import DocumentUploadError
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentResponse(BaseModel):
    """Response model for a claim document record."""

    id: str
    claim_id: str
    doc_type: str
    file_name: str
    mime_type: str
    ocr_status: str
    created_at: str

    model_config = {"from_attributes": True}


@router.post("/{claim_id}", response_model=DocumentResponse, status_code=201)
async def upload_document(
    claim_id: UUID,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    _insurer_id: str = Depends(get_insurer_id),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    """Upload a document for a claim (multipart/form-data).

    Stores the file in S3 ap-south-1 and creates a DB record with ocr_status=PENDING.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    file_bytes = await file.read()
    mime_type = file.content_type or "application/octet-stream"
    try:
        doc = await service.upload_document(
            claim_id=claim_id,
            file_bytes=file_bytes,
            file_name=file.filename,
            mime_type=mime_type,
            doc_type=doc_type,
        )
    except DocumentUploadError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return _to_doc_response(doc)


@router.get("/{claim_id}", response_model=list[DocumentResponse])
async def list_documents(
    claim_id: UUID,
    _insurer_id: str = Depends(get_insurer_id),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentResponse]:
    """List all documents attached to a claim."""
    docs = await service.list_documents(claim_id)
    return [_to_doc_response(d) for d in docs]


@router.get("/{claim_id}/{document_id}/download-url")
async def get_download_url(
    claim_id: UUID,
    document_id: UUID,
    _insurer_id: str = Depends(get_insurer_id),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    """Generate a pre-signed S3 URL for document download (valid 15 minutes)."""
    try:
        url = await service.get_presigned_url(claim_id, document_id)
    except DocumentUploadError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"url": url, "expires_in": 900}


def _to_doc_response(doc: object) -> DocumentResponse:
    """Convert ClaimDocumentORM to DocumentResponse."""
    return DocumentResponse(
        id=str(doc.id),  # type: ignore[attr-defined]
        claim_id=str(doc.claim_id),  # type: ignore[attr-defined]
        doc_type=doc.doc_type,  # type: ignore[attr-defined]
        file_name=doc.file_name,  # type: ignore[attr-defined]
        mime_type=doc.mime_type,  # type: ignore[attr-defined]
        ocr_status=doc.ocr_status,  # type: ignore[attr-defined]
        created_at=doc.created_at.isoformat(),  # type: ignore[attr-defined]
    )
