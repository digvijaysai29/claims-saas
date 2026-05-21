"""Unit tests for domain/claim.py: ClaimStatus transitions and Claim entity."""

import pytest

from app.domain.claim import Claim, ClaimStatus, ClaimType


class TestClaimStatusTransitions:
    """Verify the forward-only state machine in ClaimStatus.can_transition_to."""

    def test_submitted_can_advance_to_ingesting(self) -> None:
        assert ClaimStatus.SUBMITTED.can_transition_to(ClaimStatus.INGESTING) is True

    def test_submitted_cannot_skip_to_extracted(self) -> None:
        assert ClaimStatus.SUBMITTED.can_transition_to(ClaimStatus.EXTRACTED) is False

    def test_ingesting_can_advance_to_extracted(self) -> None:
        assert ClaimStatus.INGESTING.can_transition_to(ClaimStatus.EXTRACTED) is True

    def test_extracted_advances_to_scored(self) -> None:
        assert ClaimStatus.EXTRACTED.can_transition_to(ClaimStatus.SCORED) is True

    def test_scored_can_advance_to_recommended(self) -> None:
        assert ClaimStatus.SCORED.can_transition_to(ClaimStatus.RECOMMENDED) is True

    def test_scored_can_escalate(self) -> None:
        assert ClaimStatus.SCORED.can_transition_to(ClaimStatus.ESCALATED) is True

    def test_recommended_advances_to_pending_review(self) -> None:
        assert ClaimStatus.RECOMMENDED.can_transition_to(ClaimStatus.PENDING_REVIEW) is True

    def test_pending_review_can_be_approved(self) -> None:
        assert ClaimStatus.PENDING_REVIEW.can_transition_to(ClaimStatus.APPROVED) is True

    def test_pending_review_can_be_rejected(self) -> None:
        assert ClaimStatus.PENDING_REVIEW.can_transition_to(ClaimStatus.REJECTED) is True

    def test_approved_is_terminal(self) -> None:
        for next_status in ClaimStatus:
            assert ClaimStatus.APPROVED.can_transition_to(next_status) is False

    def test_rejected_is_terminal(self) -> None:
        for next_status in ClaimStatus:
            assert ClaimStatus.REJECTED.can_transition_to(next_status) is False

    def test_escalated_can_return_to_pending_review(self) -> None:
        assert ClaimStatus.ESCALATED.can_transition_to(ClaimStatus.PENDING_REVIEW) is True

    def test_cannot_regress_from_pending_review_to_submitted(self) -> None:
        assert ClaimStatus.PENDING_REVIEW.can_transition_to(ClaimStatus.SUBMITTED) is False


class TestClaimEntity:
    """Verify Claim dataclass construction and IRDAI retention enforcement."""

    def test_default_status_is_submitted(self) -> None:
        claim = Claim(insurer_id="INS001", policy_number="POL-001")
        assert claim.status == ClaimStatus.SUBMITTED

    def test_default_claim_type_is_health(self) -> None:
        claim = Claim()
        assert claim.claim_type == ClaimType.HEALTH

    def test_retention_until_is_seven_years_after_created_at(self) -> None:
        claim = Claim()
        delta = claim.retention_until - claim.created_at
        assert delta.days >= 7 * 365

    def test_custom_retention_years(self) -> None:
        claim = Claim(retention_years=10)
        delta = claim.retention_until - claim.created_at
        assert delta.days >= 10 * 365

    def test_unique_ids_generated_per_instance(self) -> None:
        c1 = Claim()
        c2 = Claim()
        assert c1.id != c2.id

    def test_reasoning_chain_defaults_to_empty_list(self) -> None:
        claim = Claim()
        assert claim.reasoning_chain == []

    def test_approved_amount_defaults_to_none(self) -> None:
        claim = Claim()
        assert claim.approved_amount is None
