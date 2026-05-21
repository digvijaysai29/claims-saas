"""PolicyMatchAgent: validate claim against policy dates, coverage, and exclusions."""

from datetime import date

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.domain.policy import Policy
from app.exceptions import PolicyNotFoundError
from app.infra.db.repositories.claim_repo import ClaimRepository
from app.infra.db.repositories.policy_repo import PolicyRepository

logger = structlog.get_logger(__name__)


class PolicyMatchAgent(BaseAgent):
    """Validates the claim against its associated policy."""

    name = "PolicyMatchAgent"

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with injected session."""
        super().__init__(session)
        self._claim_repo = ClaimRepository(session)
        self._policy_repo = PolicyRepository(session)

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Check policy dates, coverage, and exclusions for the claim."""
        from uuid import UUID  # noqa: PLC0415

        claim_id = UUID(agent_input.claim_id)
        reasoning: list[str] = []
        reasoning.append(f"[{self.name}] Starting policy match for claim {claim_id}")

        claim = await self._claim_repo.get_by_id(claim_id)
        policy_orm = await self._fetch_policy(claim.policy_number, reasoning)
        if policy_orm is None:
            return AgentResult(
                success=False,
                reasoning_chain=reasoning,
                output={"policy_match": False},
                error="Policy not found",
            )

        check_date = _parse_date(agent_input.state.get("admission_date", ""))
        coverage_ok = _check_coverage(policy_orm, check_date, reasoning)
        exclusion_ok = _check_exclusions(
            policy_orm, agent_input.state.get("diagnosis_code", ""), reasoning
        )
        similar = await self._policy_repo.similarity_search([], limit=3)
        reasoning.append(
            f"[{self.name}] Found {len(similar)} similar historical claims for adjudicator reference"
        )

        match_ok = coverage_ok and exclusion_ok
        reasoning.append(f"[{self.name}] Policy match result: {match_ok}")
        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={
                "policy_match": match_ok,
                "policy_number": claim.policy_number,
                "coverage_check": coverage_ok,
                "exclusion_check": exclusion_ok,
                "similar_claims_count": len(similar),
            },
        )

    async def _fetch_policy(
        self, policy_number: str, reasoning: list[str]
    ) -> object | None:
        """Fetch policy ORM row; log and return None if not found."""
        try:
            return await self._policy_repo.get_by_policy_number(policy_number)
        except PolicyNotFoundError:
            reasoning.append(f"[{self.name}] Policy '{policy_number}' not found in DB")
            return None


def _parse_date(date_str: str) -> date:
    """Parse ISO date string; return today on failure."""
    try:
        return date.fromisoformat(date_str[:10])
    except (ValueError, TypeError):
        return date.today()


def _check_coverage(policy_orm: object, check_date: date, reasoning: list[str]) -> bool:
    """Check if policy is active on the admission date."""
    valid_from = getattr(policy_orm, "valid_from", None)
    valid_until = getattr(policy_orm, "valid_until", None)
    if valid_from is None or valid_until is None:
        reasoning.append(f"[PolicyMatchAgent] Coverage check: UNKNOWN (missing dates)")
        return True
    vf = valid_from.date() if hasattr(valid_from, "date") else valid_from
    vu = valid_until.date() if hasattr(valid_until, "date") else valid_until
    ok = vf <= check_date <= vu
    status = "ACTIVE" if ok else "EXPIRED/NOT_STARTED"
    reasoning.append(
        f"[PolicyMatchAgent] Coverage check: {status} "
        f"(policy {vf} → {vu}, admission {check_date})"
    )
    return ok


def _check_exclusions(policy_orm: object, diagnosis_code: str, reasoning: list[str]) -> bool:
    """Check if diagnosis is excluded by policy."""
    exclusions = getattr(policy_orm, "exclusions", []) or []
    for excl in exclusions:
        diag_codes = excl.get("diagnosis_codes", []) if isinstance(excl, dict) else []
        if diagnosis_code and diagnosis_code in diag_codes:
            reasoning.append(
                f"[PolicyMatchAgent] Exclusion FIRED: diagnosis {diagnosis_code} "
                f"excluded by clause {excl.get('code', 'unknown')}"
            )
            return False
    reasoning.append(
        f"[PolicyMatchAgent] Exclusion check: clear for diagnosis '{diagnosis_code}'"
    )
    return True
