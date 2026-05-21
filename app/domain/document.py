"""Domain model: ClaimDocument and DocumentType.

Zero framework imports — pure Python dataclasses and enums.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class DocumentType(str, Enum):
    """Supported document types for a claim submission."""

    DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY"
    HOSPITAL_BILL = "HOSPITAL_BILL"
    PRESCRIPTION = "PRESCRIPTION"
    LAB_REPORT = "LAB_REPORT"
    POLICY_DOCUMENT = "POLICY_DOCUMENT"
    IDENTITY_PROOF = "IDENTITY_PROOF"
    OTHER = "OTHER"


class OcrStatus(str, Enum):
    """OCR processing state for a document."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class ClaimDocument:
    """A single document attached to a claim.

    Stores the S3 key, metadata, and the result of OCR extraction.
    ``extracted_fields`` is populated by the DocumentIngestionAgent after
    Sarvam Vision processes the file.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str = ""
    doc_type: DocumentType = DocumentType.OTHER
    s3_key: str = ""
    file_name: str = ""
    mime_type: str = "application/pdf"
    ocr_status: OcrStatus = OcrStatus.PENDING
    extracted_fields: dict[str, object] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
