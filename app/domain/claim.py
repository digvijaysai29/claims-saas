"""Domain model: Claim entity, ClaimStatus, and ClaimType.

This module has zero framework imports — pure Python dataclasses and enums.
Domain logic lives here; infrastructure and framework concerns live elsewhere.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum


class ClaimType(str, Enum):
    """The category of insurance claim."""

    HEALTH = "HEALTH"
    MOTOR = "MOTOR"
    PROPERTY = "PROPERTY"


class ClaimStatus(str, Enum):
    """Lifecycle states of a claim through the processing pipeline."""

    SUBMITTED = "SUBMITTED"
    INGESTING = "INGESTING"
    EXTRACTED = "EXTRACTED"
    SCORED = "SCORED"
    RECOMMENDED = "RECOMMENDED"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"

    def can_transition_to(self, next_status: ClaimStatus) -> bool:
        """Return True if this status may legally transition to *next_status*.

        Enforces the forward-only state machine so agents cannot regress claims.
        """
        allowed: dict[ClaimStatus, set[ClaimStatus]] = {
            ClaimStatus.SUBMITTED: {ClaimStatus.INGESTING},
            ClaimStatus.INGESTING: {ClaimStatus.EXTRACTED},
            ClaimStatus.EXTRACTED: {ClaimStatus.SCORED},
            ClaimStatus.SCORED: {ClaimStatus.RECOMMENDED, ClaimStatus.ESCALATED},
            ClaimStatus.RECOMMENDED: {ClaimStatus.PENDING_REVIEW},
            ClaimStatus.PENDING_REVIEW: {
                ClaimStatus.APPROVED,
                ClaimStatus.REJECTED,
                ClaimStatus.ESCALATED,
            },
            ClaimStatus.ESCALATED: {ClaimStatus.PENDING_REVIEW},
            ClaimStatus.APPROVED: set(),
            ClaimStatus.REJECTED: set(),
        }
        return next_status in allowed.get(self, set())


@dataclass
class Claim:
    """Core domain entity representing an insurance claim.

    ``retention_until`` is always set to ``created_at + DATA_RETENTION_YEARS``
    to satisfy IRDAI data-retention requirements.  The default is 7 years.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    insurer_id: str = ""
    policy_number: str = ""
    claimant_name: str = ""
    claimant_phone: str = ""
    claim_type: ClaimType = ClaimType.HEALTH
    status: ClaimStatus = ClaimStatus.SUBMITTED
    claim_amount: float = 0.0
    approved_amount: float | None = None
    fraud_score: float | None = None
    reasoning_chain: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    retention_until: datetime = field(init=False)
    submitted_by: str = ""
    retention_years: int = field(default=7, repr=False)

    def __post_init__(self) -> None:
        """Set retention_until unconditionally after construction."""
        self.retention_until = self.created_at + timedelta(
            days=self.retention_years * 365
        )
