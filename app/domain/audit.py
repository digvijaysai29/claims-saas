"""Domain model: AuditEntry and ActorType.

Every agent invocation and human decision must write an AuditEntry.
This is an IRDAI-mandatory immutable record.  The corresponding
repository only supports INSERT operations.

Zero framework imports — pure Python dataclasses and enums.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class ActorType(str, Enum):
    """Who or what produced this audit event."""

    AGENT = "AGENT"
    HUMAN = "HUMAN"
    HTTP_REQUEST = "HTTP_REQUEST"


@dataclass
class AuditEntry:
    """Immutable record of a single agent or human action on a claim.

    Fields mirror the ``audit_entries`` DB table.  There is deliberately
    no ``updated_at`` column — IRDAI requires these records to be
    append-only.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str = ""
    agent_name: str = ""
    action: str = ""
    input_snapshot: dict[str, object] = field(default_factory=dict)
    output_snapshot: dict[str, object] = field(default_factory=dict)
    reasoning_chain: list[str] = field(default_factory=list)
    actor_id: str = ""
    actor_type: ActorType = ActorType.AGENT
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
