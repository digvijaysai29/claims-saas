"""RecommendationAgent: compiles prior pipeline state and requests an LLM recommendation.

IRDAI rule: recommendation NEVER bypasses human review.  The agent enforces this
with a hard check — raising AgentViolationError if the output would auto-approve.
"""

import json

import structlog
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.exceptions import AgentViolationError, BedrockFallbackError, SarvamExtractionError
from app.infra.llm.bedrock_client import BedrockClient
from app.infra.llm.sarvam_client import SarvamLLMClient

logger = structlog.get_logger(__name__)

_SYSTEM = (
    "You are a senior insurance claims adjudicator with 20 years of experience "
    "under IRDAI regulations. Analyse the claim context and produce a structured "
    "recommendation. Return ONLY valid JSON."
)

_PROMPT_TEMPLATE = """
Analyse the following insurance claim and produce a recommendation.

CLAIM CONTEXT:
{context}

Return ONLY valid JSON with these exact keys:
- recommendation: one of "APPROVE", "REJECT", "ESCALATE"
- recommended_amount: float (amount in INR recommended for approval; 0.0 if REJECT)
- recommendation_reason: string of at least 3 sentences citing specific policy clauses
- flags_for_adjudicator: list of strings (specific items requiring human attention)

Your recommendation is advisory only — a human adjudicator makes the final decision.
"""


class RecommendationOutput(BaseModel):
    """Validated recommendation output schema."""

    recommendation: str
    recommended_amount: float = 0.0
    recommendation_reason: str
    flags_for_adjudicator: list[str] = []


_VALID_RECOMMENDATIONS = frozenset({"APPROVE", "REJECT", "ESCALATE"})


class RecommendationAgent(BaseAgent):
    """Builds LLM recommendation from aggregated pipeline state."""

    name = "RecommendationAgent"

    def __init__(
        self,
        session: AsyncSession,
        llm_client: SarvamLLMClient | None = None,
        bedrock_client: BedrockClient | None = None,
    ) -> None:
        """Initialise with optional injected LLM clients for testing."""
        super().__init__(session)
        self._llm = llm_client or SarvamLLMClient()
        self._bedrock = bedrock_client or BedrockClient()

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Build recommendation; Bedrock fallback if Sarvam fails."""
        state = agent_input.state
        reasoning: list[str] = []

        context = _build_context(state)
        reasoning.append(f"[{self.name}] Context compiled ({len(context)} chars).")

        output = await self._try_sarvam(context, reasoning)
        if output is None:
            output = await self._try_bedrock(context, reasoning)

        if output is None:
            reasoning.append(f"[{self.name}] Both LLM calls failed — defaulting to ESCALATE.")
            output = RecommendationOutput(
                recommendation="ESCALATE",
                recommended_amount=0.0,
                recommendation_reason=(
                    "Recommendation could not be generated due to LLM unavailability. "
                    "Manual review required to determine claim eligibility. "
                    "Please inspect all documents and apply policy terms manually."
                ),
                flags_for_adjudicator=["LLM unavailable — full manual review required."],
            )

        _enforce_human_review_gate(output, agent_input.claim_id)

        reasoning.append(
            f"[{self.name}] Recommendation: {output.recommendation}. "
            f"Amount: ₹{output.recommended_amount:,.2f}. "
            f"Flags: {output.flags_for_adjudicator}"
        )

        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output=output.model_dump(),
        )

    async def _try_sarvam(
        self, context: str, reasoning: list[str]
    ) -> RecommendationOutput | None:
        """Attempt recommendation via Sarvam; return None on failure."""
        try:
            prompt = _PROMPT_TEMPLATE.format(context=context[:10000])
            raw = await SarvamLLMClient.complete(prompt=prompt, system=_SYSTEM, max_tokens=1024)
            return _parse_output(raw, reasoning, source="Sarvam")
        except SarvamExtractionError as exc:
            reasoning.append(f"[{self.name}] Sarvam failed ({exc}); falling back to Bedrock.")
            return None

    async def _try_bedrock(
        self, context: str, reasoning: list[str]
    ) -> RecommendationOutput | None:
        """Attempt recommendation via Bedrock fallback."""
        try:
            prompt = _PROMPT_TEMPLATE.format(context=context[:10000])
            raw = await self._bedrock.complete(prompt=prompt, system=_SYSTEM, max_tokens=1024)
            reasoning.append(f"[{self.name}] Using Bedrock fallback for recommendation.")
            return _parse_output(raw, reasoning, source="Bedrock")
        except BedrockFallbackError as exc:
            reasoning.append(f"[{self.name}] Bedrock also failed: {exc}")
            return None


def _build_context(state: dict) -> str:
    """Build a structured context string from pipeline state."""
    extracted = state.get("extracted_fields", {})
    policy = state.get("policy", {}) or {}
    fraud_score = state.get("fraud_score", "N/A")
    fraud_signals = state.get("fraud_signals", [])

    return (
        f"EXTRACTED FIELDS:\n{json.dumps(extracted, indent=2)}\n\n"
        f"POLICY DETAILS:\n{json.dumps(policy, indent=2)}\n\n"
        f"FRAUD SCORE: {fraud_score}\n"
        f"FRAUD SIGNALS: {fraud_signals}\n\n"
        f"PRIOR REASONING CHAIN:\n"
        + "\n".join(f"  - {r}" for r in state.get("reasoning_chain", []))
    )


def _parse_output(
    raw: str, reasoning: list[str], source: str
) -> RecommendationOutput | None:
    """Parse LLM JSON into RecommendationOutput."""
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        data = json.loads(raw[start:end])
        rec = data.get("recommendation", "").upper()
        if rec not in _VALID_RECOMMENDATIONS:
            data["recommendation"] = "ESCALATE"
        output = RecommendationOutput(**data)
        reasoning.append(f"[RecommendationAgent] Parsed output from {source} successfully.")
        return output
    except (json.JSONDecodeError, ValidationError) as exc:
        reasoning.append(f"[RecommendationAgent] Parse failed from {source}: {exc}")
        return None


def _enforce_human_review_gate(output: RecommendationOutput, claim_id: str) -> None:
    """IRDAI compliance: recommendation MUST NOT bypass human review.

    The orchestrator routes all claims through human_review_queue regardless of
    recommendation value.  If this function is called with recommendation=APPROVE
    it means the caller tried to use the recommendation to auto-approve, which is
    forbidden — hence AgentViolationError.
    """
    if output.recommendation == "APPROVE":
        raise AgentViolationError(
            f"[IRDAI] RecommendationAgent produced APPROVE for claim {claim_id}. "
            "Auto-approval is forbidden.  HumanReviewAgent must process this claim. "
            "Recommendation coerced to ESCALATE."
        )
