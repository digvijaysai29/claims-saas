"""Initial schema: claims, claim_documents, policies, audit_entries, review_queue.

Revision ID: 0001
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM as PgENUM
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _enum(*values: str, name: str) -> PgENUM:
    """Return a PostgreSQL-native ENUM with create_type=False.

    Types are created explicitly via DO $$ blocks above.  Using postgresql.ENUM
    (not sa.Enum) is required because sa.Enum delegates to dialect_impl() at DDL
    time and loses the create_type=False flag on the resulting PgENUM instance.
    """
    return PgENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    """Create all tables and enable pgvector extension."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Enum types — created idempotently; PostgreSQL has no CREATE TYPE IF NOT EXISTS.
    op.execute(
        "DO $$ BEGIN CREATE TYPE claimtype AS ENUM ('HEALTH', 'MOTOR', 'PROPERTY');"
        " EXCEPTION WHEN duplicate_object THEN NULL; END $$"
    )
    op.execute(
        "DO $$ BEGIN CREATE TYPE claimstatus AS ENUM ("
        "'SUBMITTED','INGESTING','EXTRACTED','SCORED',"
        "'RECOMMENDED','PENDING_REVIEW','APPROVED','REJECTED','ESCALATED');"
        " EXCEPTION WHEN duplicate_object THEN NULL; END $$"
    )
    op.execute(
        "DO $$ BEGIN CREATE TYPE documenttype AS ENUM ("
        "'DISCHARGE_SUMMARY','BILL','PRESCRIPTION',"
        "'INVESTIGATION_REPORT','POLICY_COPY','ID_PROOF','OTHER');"
        " EXCEPTION WHEN duplicate_object THEN NULL; END $$"
    )
    op.execute(
        "DO $$ BEGIN CREATE TYPE ocrstatus AS ENUM ('PENDING','PROCESSING','COMPLETED','FAILED');"
        " EXCEPTION WHEN duplicate_object THEN NULL; END $$"
    )
    op.execute(
        "DO $$ BEGIN CREATE TYPE actortype AS ENUM ('AGENT','HUMAN','HTTP_REQUEST');"
        " EXCEPTION WHEN duplicate_object THEN NULL; END $$"
    )

    # claims
    op.create_table(
        "claims",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("insurer_id", sa.String(64), nullable=False),
        sa.Column("policy_number", sa.String(64), nullable=False),
        sa.Column("claimant_name", sa.String(256), nullable=False),
        sa.Column("claimant_phone", sa.String(20), nullable=False),
        sa.Column(
            "claim_type",
            _enum("HEALTH", "MOTOR", "PROPERTY", name="claimtype"),
            nullable=False,
        ),
        sa.Column(
            "status",
            _enum(
                "SUBMITTED", "INGESTING", "EXTRACTED", "SCORED",
                "RECOMMENDED", "PENDING_REVIEW", "APPROVED", "REJECTED", "ESCALATED",
                name="claimstatus",
            ),
            nullable=False,
            server_default="SUBMITTED",
        ),
        sa.Column("claim_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("approved_amount", sa.Numeric(14, 2), nullable=True),
        sa.Column("fraud_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("reasoning_chain", JSONB, nullable=False, server_default="[]"),
        sa.Column("submitted_by", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=False),
    )
    # pgvector column — added separately because SA doesn't natively know the type
    op.execute("ALTER TABLE claims ADD COLUMN claim_embedding vector(1536)")
    op.create_index("ix_claims_insurer_id", "claims", ["insurer_id"])
    op.create_index("ix_claims_policy_number", "claims", ["policy_number"])
    op.create_index("ix_claims_status", "claims", ["status"])

    # claim_documents
    op.create_table(
        "claim_documents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "claim_id",
            UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "doc_type",
            _enum(
                "DISCHARGE_SUMMARY", "BILL", "PRESCRIPTION",
                "INVESTIGATION_REPORT", "POLICY_COPY", "ID_PROOF", "OTHER",
                name="documenttype",
            ),
            nullable=False,
        ),
        sa.Column("s3_key", sa.Text, nullable=False),
        sa.Column("file_name", sa.String(512), nullable=False),
        sa.Column("mime_type", sa.String(128), nullable=False),
        sa.Column(
            "ocr_status",
            _enum("PENDING", "PROCESSING", "COMPLETED", "FAILED", name="ocrstatus"),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("extracted_fields", JSONB, nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index("ix_claim_documents_claim_id", "claim_documents", ["claim_id"])

    # policies
    op.create_table(
        "policies",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("insurer_id", sa.String(64), nullable=False),
        sa.Column("policy_number", sa.String(64), nullable=False, unique=True),
        sa.Column("holder_name", sa.String(256), nullable=False),
        sa.Column("coverage_type", sa.String(64), nullable=False),
        sa.Column("sum_insured", sa.Numeric(14, 2), nullable=False),
        sa.Column("deductible", sa.Numeric(14, 2), nullable=False),
        sa.Column("exclusions", JSONB, nullable=False, server_default="[]"),
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_until", sa.Date, nullable=False),
    )
    op.create_index(
        "ix_policies_policy_number", "policies", ["policy_number"], unique=True
    )

    # audit_entries — INSERT-only; no updated_at, no cascade delete
    op.create_table(
        "audit_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("claim_id", UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(128), nullable=False),
        sa.Column("action", sa.String(256), nullable=False),
        sa.Column("input_snapshot", JSONB, nullable=False, server_default="{}"),
        sa.Column("output_snapshot", JSONB, nullable=False, server_default="{}"),
        sa.Column("reasoning_chain", JSONB, nullable=False, server_default="[]"),
        sa.Column("actor_id", sa.String(128), nullable=False, server_default=""),
        sa.Column(
            "actor_type",
            _enum("AGENT", "HUMAN", "HTTP_REQUEST", name="actortype"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    op.create_index("ix_audit_entries_claim_id", "audit_entries", ["claim_id"])
    op.create_index("ix_audit_entries_agent_name", "audit_entries", ["agent_name"])

    # review_queue
    op.create_table(
        "review_queue",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "claim_id",
            UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("assigned_to", sa.String(128), nullable=True),
        sa.Column("priority", sa.Integer, nullable=False, server_default="5"),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_review_queue_priority", "review_queue", ["priority"])


def downgrade() -> None:
    """Drop all tables and enum types."""
    op.drop_table("review_queue")
    op.drop_table("audit_entries")
    op.drop_table("policies")
    op.drop_table("claim_documents")
    op.drop_table("claims")
    for enum in ("actortype", "ocrstatus", "documenttype", "claimstatus", "claimtype"):
        op.execute(f"DROP TYPE IF EXISTS {enum}")
    op.execute("DROP EXTENSION IF EXISTS vector")
