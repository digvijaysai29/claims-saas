"""LangGraph orchestrator wiring all claims processing agents into a StateGraph.

Pipeline order:
  document_ingestion → extraction → policy_match → fraud_scoring
  → [conditional] → recommendation → human_review_queue

Conditional edge after fraud_scoring:
  - fraud_score > 0.75 → go directly to human_review_queue (priority=1, skip recommendation)
  - otherwise → recommendation → human_review_queue

IRDAI rule: ALL claims must pass through human_review_queue. Auto-approval is forbidden.
"""

from typing import TypedDict

import structlog
from langgraph.graph import END, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput
from app.agents.document_ingestion import DocumentIngestionAgent
from app.agents.extraction import ExtractionAgent
from app.agents.fraud_scoring import FraudScoringAgent
from app.agents.human_review import HumanReviewAgent
from app.agents.policy_match import PolicyMatchAgent
from app.agents.recommendation import RecommendationAgent

logger = structlog.get_logger(__name__)

_HIGH_FRAUD_THRESHOLD = 0.75


class ClaimState(TypedDict):
    """Shared state passed between all pipeline nodes."""

    claim_id: str
    document_url: str | None
    documents: list[dict]
    extracted_fields: dict
    policy: dict | None
    fraud_score: float | None
    fraud_signals: list[str]
    recommendation: str | None
    recommended_amount: float | None
    flags_for_adjudicator: list[str]
    reasoning_chain: list[str]
    status: str
    error: str | None


async def _run_document_ingestion(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: download and OCR all claim documents."""
    agent = DocumentIngestionAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    if result.success:
        updated["documents"] = result.output.get("documents", state["documents"])
        updated["status"] = "INGESTED"
    else:
        updated["error"] = result.error
        updated["status"] = "INGESTION_FAILED"
    return updated  # type: ignore[return-value]


async def _run_extraction(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: extract structured fields from OCR output."""
    agent = ExtractionAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    if result.success:
        updated["extracted_fields"] = result.output
        updated["status"] = "EXTRACTED"
    else:
        updated["error"] = result.error
        updated["status"] = "EXTRACTION_FAILED"
    return updated  # type: ignore[return-value]


async def _run_policy_match(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: match claim to policy and check coverage."""
    agent = PolicyMatchAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    if result.success:
        updated["policy"] = result.output
        updated["status"] = "POLICY_MATCHED"
    else:
        updated["error"] = result.error
        updated["status"] = "POLICY_MATCH_FAILED"
    return updated  # type: ignore[return-value]


async def _run_fraud_scoring(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: compute fraud score and identify signals."""
    agent = FraudScoringAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    if result.success:
        updated["fraud_score"] = result.output.get("fraud_score", 0.0)
        updated["fraud_signals"] = result.output.get("fraud_signals", [])
        updated["status"] = "SCORED"
    else:
        updated["error"] = result.error
        updated["status"] = "SCORING_FAILED"
    return updated  # type: ignore[return-value]


async def _run_recommendation(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: generate LLM recommendation (advisory only, never auto-approves)."""
    agent = RecommendationAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    if result.success:
        updated["recommendation"] = result.output.get("recommendation")
        updated["recommended_amount"] = result.output.get("recommended_amount")
        updated["flags_for_adjudicator"] = result.output.get("flags_for_adjudicator", [])
        updated["status"] = "RECOMMENDED"
    else:
        updated["error"] = result.error
        updated["status"] = "RECOMMENDATION_FAILED"
    return updated  # type: ignore[return-value]


async def _run_human_review_queue(state: ClaimState, session: AsyncSession) -> ClaimState:
    """Node: enqueue claim for human adjudicator review (mandatory per IRDAI)."""
    agent = HumanReviewAgent(session)
    result = await agent.run(AgentInput(claim_id=state["claim_id"], state=dict(state)))
    updated = dict(state)
    updated["reasoning_chain"] = state["reasoning_chain"] + result.reasoning_chain
    updated["status"] = "PENDING_REVIEW"
    if not result.success:
        updated["error"] = result.error
    return updated  # type: ignore[return-value]


def _route_after_fraud_scoring(state: ClaimState) -> str:
    """Conditional edge: high fraud_score → skip recommendation, go to review directly."""
    fraud_score = float(state.get("fraud_score") or 0.0)
    if fraud_score > _HIGH_FRAUD_THRESHOLD:
        logger.info(
            "orchestrator.fraud_escalation",
            claim_id=state["claim_id"],
            fraud_score=fraud_score,
        )
        return "human_review_queue"
    return "recommendation"


def build_pipeline(session: AsyncSession) -> StateGraph:
    """Construct and compile the LangGraph StateGraph for the claims pipeline.

    Args:
        session: Async SQLAlchemy session injected per-request.

    Returns:
        Compiled LangGraph graph ready for ``ainvoke``.
    """

    async def doc_ingestion_node(state: ClaimState) -> ClaimState:
        return await _run_document_ingestion(state, session)

    async def extraction_node(state: ClaimState) -> ClaimState:
        return await _run_extraction(state, session)

    async def policy_match_node(state: ClaimState) -> ClaimState:
        return await _run_policy_match(state, session)

    async def fraud_scoring_node(state: ClaimState) -> ClaimState:
        return await _run_fraud_scoring(state, session)

    async def recommendation_node(state: ClaimState) -> ClaimState:
        return await _run_recommendation(state, session)

    async def human_review_node(state: ClaimState) -> ClaimState:
        return await _run_human_review_queue(state, session)

    graph: StateGraph = StateGraph(ClaimState)

    graph.add_node("document_ingestion", doc_ingestion_node)
    graph.add_node("extraction", extraction_node)
    graph.add_node("policy_match", policy_match_node)
    graph.add_node("fraud_scoring", fraud_scoring_node)
    graph.add_node("ai_recommendation", recommendation_node)
    graph.add_node("human_review_queue", human_review_node)

    graph.set_entry_point("document_ingestion")
    graph.add_edge("document_ingestion", "extraction")
    graph.add_edge("extraction", "policy_match")
    graph.add_edge("policy_match", "fraud_scoring")
    graph.add_conditional_edges(
        "fraud_scoring",
        _route_after_fraud_scoring,
        {
            "recommendation": "ai_recommendation",
            "human_review_queue": "human_review_queue",
        },
    )
    graph.add_edge("ai_recommendation", "human_review_queue")
    graph.add_edge("human_review_queue", END)

    return graph.compile()


async def run_claim_pipeline(
    claim_id: str, session: AsyncSession, source_url: str | None = None
) -> ClaimState:
    """Execute the full claim processing pipeline for the given claim.

    Args:
        claim_id: UUID string of the claim to process.
        session: Async DB session (injected per-request via FastAPI dependency).

    Returns:
        Final pipeline state after all nodes have executed.
    """
    pipeline = build_pipeline(session)
    initial_state: ClaimState = {
        "claim_id": claim_id,
        "document_url": source_url,
        "documents": [],
        "extracted_fields": {},
        "policy": None,
        "fraud_score": None,
        "fraud_signals": [],
        "recommendation": None,
        "recommended_amount": None,
        "flags_for_adjudicator": [],
        "reasoning_chain": [],
        "status": "SUBMITTED",
        "error": None,
    }
    logger.info("orchestrator.pipeline.start", claim_id=claim_id)
    final_state: ClaimState = await pipeline.ainvoke(initial_state)
    logger.info(
        "orchestrator.pipeline.done",
        claim_id=claim_id,
        status=final_state.get("status"),
        fraud_score=final_state.get("fraud_score"),
    )
    return final_state
