"""NotificationAgent: sends WhatsApp and email notifications on claim status changes.

All templates are fetched from the in-memory template registry.
External calls (Gupshup WhatsApp, SMTP) are wrapped in tenacity retry.
On total failure, the notification intent is logged to audit_entries (IRDAI fallback).
"""

import smtplib
from email.message import EmailMessage
from uuid import UUID

import httpx
import structlog
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.config import get_settings
from app.domain.audit import ActorType
from app.infra.db.models import AuditEntryORM

logger = structlog.get_logger(__name__)

_RETRY_KWARGS = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((httpx.HTTPError, OSError)),
    reraise=False,
)

_TEMPLATES: dict[str, str] = {
    "APPROVED": (
        "Your claim {claim_id} for ₹{amount} has been approved. "
        "The amount will be disbursed within 3-5 business days as per IRDAI TAT norms."
    ),
    "REJECTED": (
        "Your claim {claim_id} has been rejected. "
        "Reason: {reason}. "
        "You may appeal this decision within 30 days per IRDAI grievance redressal guidelines."
    ),
    "ESCALATED": (
        "Your claim {claim_id} requires additional review by our senior adjudication team. "
        "We will contact you within 2 business days."
    ),
}


class NotificationAgent(BaseAgent):
    """Sends WhatsApp and email notifications; logs failures to audit log."""

    name = "NotificationAgent"

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Send WhatsApp + email; log fallback on total delivery failure."""
        claim_id = agent_input.claim_id
        state = agent_input.state
        reasoning: list[str] = []

        decision: str = state.get("decision", "ESCALATED")
        approved_amount: float = float(state.get("approved_amount") or 0.0)
        claimant_phone: str = state.get("claimant_phone", "")
        claimant_email: str = state.get("claimant_email", "")
        reason: str = state.get("reason", "")

        message = _render_template(decision, claim_id, approved_amount, reason)
        reasoning.append(
            f"[{self.name}] Rendering template for decision '{decision}'. "
            f"Phone present: {bool(claimant_phone)}. Email present: {bool(claimant_email)}."
        )

        wa_sent = await _send_whatsapp(claimant_phone, message, reasoning, self.name)
        email_sent = await _send_email(claimant_email, decision, message, reasoning, self.name)

        if not wa_sent and not email_sent:
            await self._log_notification_fallback(
                UUID(claim_id), decision, message, "all_channels_failed"
            )
            reasoning.append(
                f"[{self.name}] Both channels failed — notification intent logged to audit."
            )

        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={
                "whatsapp_sent": wa_sent,
                "email_sent": email_sent,
                "decision": decision,
            },
        )

    async def _log_notification_fallback(
        self, claim_id: UUID, decision: str, message: str, failure_reason: str
    ) -> None:
        """Log notification intent to audit_entries as IRDAI-required fallback record."""
        entry = AuditEntryORM(
            claim_id=claim_id,
            agent_name=self.name,
            action="notification.fallback_log",
            actor_type=ActorType.AGENT.value,
            input_snapshot={"decision": decision, "failure_reason": failure_reason},
            output_snapshot={"message": message},
            reasoning_chain=[
                f"[{self.name}] Notification delivery failed on all channels; intent recorded."
            ],
        )
        self._session.add(entry)
        await self._session.flush()


def _render_template(
    decision: str, claim_id: str, approved_amount: float, reason: str
) -> str:
    """Render a notification message from the in-memory template registry."""
    template = _TEMPLATES.get(decision, _TEMPLATES["ESCALATED"])
    short_id = claim_id[-8:] if len(claim_id) > 8 else claim_id
    return template.format(
        claim_id=short_id,
        amount=f"{approved_amount:,.2f}",
        reason=reason or "see attached decision letter",
    )


async def _send_whatsapp(
    phone: str, message: str, reasoning: list[str], agent_name: str
) -> bool:
    """Send WhatsApp message via Gupshup API (India-hosted)."""
    settings = get_settings()
    if not phone or not settings.GUPSHUP_API_KEY:
        reasoning.append(f"[{agent_name}] WhatsApp skipped: phone or API key not configured.")
        return False
    try:
        await _post_gupshup(phone, message, settings)
        reasoning.append(f"[{agent_name}] WhatsApp sent to ****{phone[-4:]}.")
        return True
    except Exception as exc:
        reasoning.append(f"[{agent_name}] WhatsApp delivery failed: {exc}")
        return False


@retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
async def _post_gupshup(phone: str, message: str, settings: object) -> None:
    """POST to Gupshup WhatsApp API with tenacity retry."""
    escaped = message.replace('"', "'")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            "https://api.gupshup.io/sm/api/v1/msg",
            data={
                "channel": "whatsapp",
                "source": settings.GUPSHUP_APP_NAME,  # type: ignore[attr-defined]
                "destination": phone,
                "message": f'{{"type": "text", "text": "{escaped}"}}',
                "src.name": settings.GUPSHUP_APP_NAME,  # type: ignore[attr-defined]
            },
            headers={"apikey": settings.GUPSHUP_API_KEY},  # type: ignore[attr-defined]
        )
        response.raise_for_status()


async def _send_email(
    email: str, decision: str, message: str, reasoning: list[str], agent_name: str
) -> bool:
    """Send email via configured SMTP server."""
    settings = get_settings()
    if not email or not settings.SMTP_HOST:
        reasoning.append(f"[{agent_name}] Email skipped: address or SMTP host not configured.")
        return False
    try:
        _smtp_send(email, decision, message, settings)
        reasoning.append(f"[{agent_name}] Email sent to ...{email[-10:]}.")
        return True
    except Exception as exc:
        reasoning.append(f"[{agent_name}] Email delivery failed: {exc}")
        return False


def _smtp_send(email: str, decision: str, body: str, settings: object) -> None:
    """Send via SMTP (synchronous — acceptable for notification fire-and-forget)."""
    msg = EmailMessage()
    msg["Subject"] = f"Insurance claim update: {decision}"
    msg["From"] = settings.SMTP_FROM  # type: ignore[attr-defined]
    msg["To"] = email
    msg.set_content(body)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:  # type: ignore[attr-defined]
        smtp.starttls()
        smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)  # type: ignore[attr-defined]
        smtp.send_message(msg)
