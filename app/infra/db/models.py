"""SQLAlchemy ORM models mirroring the Alembic migration schema.

Every model that represents a claim record sets ``retention_until`` in
``__init__`` to ``created_at + DATA_RETENTION_YEARS`` unconditionally.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ENUM as PgENUM
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# PostgreSQL ENUM types — create_type=False because types are created by migrations.
_claimtype = PgENUM("HEALTH", "MOTOR", "PROPERTY", name="claimtype", create_type=False)
_claimstatus = PgENUM(
    "SUBMITTED", "INGESTING", "EXTRACTED", "SCORED",
    "RECOMMENDED", "PENDING_REVIEW", "APPROVED", "REJECTED", "ESCALATED",
    name="claimstatus", create_type=False,
)
_documenttype = PgENUM(
    "DISCHARGE_SUMMARY", "BILL", "PRESCRIPTION",
    "INVESTIGATION_REPORT", "POLICY_COPY", "ID_PROOF", "OTHER",
    name="documenttype", create_type=False,
)
_ocrstatus = PgENUM("PENDING", "PROCESSING", "COMPLETED", "FAILED", name="ocrstatus", create_type=False)
_actortype = PgENUM("AGENT", "HUMAN", "HTTP_REQUEST", name="actortype", create_type=False)

from app.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


class ClaimORM(Base):
    """ORM model for the ``claims`` table."""

    __tablename__ = "claims"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    insurer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    policy_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    claimant_name: Mapped[str] = mapped_column(String(256), nullable=False)
    claimant_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    claim_type: Mapped[str] = mapped_column(_claimtype, nullable=False)
    status: Mapped[str] = mapped_column(_claimstatus, nullable=False, default="SUBMITTED")
    claim_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    approved_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    fraud_score: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    reasoning_chain: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    submitted_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    retention_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    documents: Mapped[list["ClaimDocumentORM"]] = relationship(
        "ClaimDocumentORM", back_populates="claim", lazy="select"
    )

    def __init__(self, **kwargs: object) -> None:
        """Set retention_until unconditionally on every new claim record."""
        super().__init__(**kwargs)
        if not self.created_at:
            self.created_at = _now()
        settings = get_settings()
        self.retention_until = self.created_at + timedelta(
            days=settings.DATA_RETENTION_YEARS * 365
        )
        if not self.updated_at:
            self.updated_at = self.created_at


class ClaimDocumentORM(Base):
    """ORM model for the ``claim_documents`` table."""

    __tablename__ = "claim_documents"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="RESTRICT"),
        nullable=False, index=True
    )
    doc_type: Mapped[str] = mapped_column(_documenttype, nullable=False)
    s3_key: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    ocr_status: Mapped[str] = mapped_column(_ocrstatus, nullable=False, default="PENDING")
    extracted_fields: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )

    claim: Mapped["ClaimORM"] = relationship("ClaimORM", back_populates="documents")


class PolicyORM(Base):
    """ORM model for the ``policies`` table."""

    __tablename__ = "policies"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    insurer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    holder_name: Mapped[str] = mapped_column(String(256), nullable=False)
    coverage_type: Mapped[str] = mapped_column(String(64), nullable=False)
    sum_insured: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    deductible: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    exclusions: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuditEntryORM(Base):
    """ORM model for the INSERT-only ``audit_entries`` table.

    No ``updated_at``.  No cascade delete.  IRDAI compliance.
    """

    __tablename__ = "audit_entries"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(256), nullable=False)
    input_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    output_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    reasoning_chain: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    actor_type: Mapped[str] = mapped_column(_actortype, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )


class ReviewQueueORM(Base):
    """ORM model for the ``review_queue`` table."""

    __tablename__ = "review_queue"
    __table_args__ = (UniqueConstraint("claim_id", name="uq_review_queue_claim_id"),)

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    claim_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False, unique=True
    )
    assigned_to: Mapped[str | None] = mapped_column(String(128), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
