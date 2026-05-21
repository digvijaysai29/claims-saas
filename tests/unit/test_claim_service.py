"""Unit tests for ClaimService using mock repository.

GateGuard facts:
1. Caller: pytest CLI via testpaths=["tests"] in pyproject.toml.
2. No existing test for ClaimService — Glob confirmed zero test_*.py in tests/unit/.
3. No data files — in-memory AsyncMock objects only (no PII).
4. User instruction: "continue the task where it was left off"
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.exceptions import ClaimNotFoundError
from app.infra.db.models import ClaimORM
from app.services.claim_service import ClaimCreateRequest, ClaimService


@pytest.fixture()
def mock_session() -> AsyncMock:
    """Return a fake async SQLAlchemy session."""
    session = AsyncMock()
    session.begin.return_value.__aenter__ = AsyncMock(return_value=None)
    session.begin.return_value.__aexit__ = AsyncMock(return_value=False)
    return session


@pytest.fixture()
def claim_orm_factory():
    """Factory for building ClaimORM-like mocks with synthetic data."""
    def _factory(**kwargs) -> MagicMock:
        orm = MagicMock(spec=ClaimORM)
        orm.id = kwargs.get("id", uuid4())
        orm.insurer_id = kwargs.get("insurer_id", "INS001")
        orm.policy_number = kwargs.get("policy_number", "POL-TEST-001")
        orm.status = kwargs.get("status", "SUBMITTED")
        orm.claim_amount = kwargs.get("claim_amount", 50000.0)
        orm.reasoning_chain = kwargs.get("reasoning_chain", [])
        return orm
    return _factory


class TestClaimServiceCreate:
    """Tests for ClaimService.create_claim."""

    @pytest.mark.asyncio()
    async def test_create_claim_returns_orm_instance(
        self, mock_session: AsyncMock, claim_orm_factory
    ) -> None:
        service = ClaimService(mock_session)
        created_orm = claim_orm_factory()

        with patch.object(service._repo, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = created_orm
            with patch("app.services.claim_service._dispatch_pipeline"):
                result = await service.create_claim(
                    ClaimCreateRequest(
                        insurer_id="INS001",
                        policy_number="POL-TEST-001",
                        claimant_name="Test Claimant",
                        claimant_phone="9000000000",
                        claim_type="HEALTH",
                        claim_amount=50000.0,
                        submitted_by="agent@ins.com",
                    )
                )

        assert result is created_orm
        mock_create.assert_awaited_once()

    @pytest.mark.asyncio()
    async def test_create_claim_dispatches_pipeline(
        self, mock_session: AsyncMock, claim_orm_factory
    ) -> None:
        service = ClaimService(mock_session)
        created_orm = claim_orm_factory()

        with patch.object(service._repo, "create", new_callable=AsyncMock) as mock_create:
            mock_create.return_value = created_orm
            with patch(
                "app.services.claim_service._dispatch_pipeline"
            ) as mock_dispatch:
                await service.create_claim(
                    ClaimCreateRequest(
                        insurer_id="INS001",
                        policy_number="POL-TEST-001",
                        claimant_name="Test Claimant",
                        claimant_phone="9000000000",
                        claim_type="HEALTH",
                        claim_amount=50000.0,
                        submitted_by="agent@ins.com",
                    )
                )

        mock_dispatch.assert_called_once_with(str(created_orm.id))


class TestClaimServiceGet:
    """Tests for ClaimService.get_claim and get_status."""

    @pytest.mark.asyncio()
    async def test_get_claim_returns_orm(
        self, mock_session: AsyncMock, claim_orm_factory
    ) -> None:
        service = ClaimService(mock_session)
        claim_id = uuid4()
        expected = claim_orm_factory(id=claim_id)

        with patch.object(
            service._repo, "get_by_id", new_callable=AsyncMock, return_value=expected
        ):
            result = await service.get_claim(claim_id)

        assert result is expected

    @pytest.mark.asyncio()
    async def test_get_claim_propagates_not_found(self, mock_session: AsyncMock) -> None:
        service = ClaimService(mock_session)
        claim_id = uuid4()

        with patch.object(
            service._repo,
            "get_by_id",
            new_callable=AsyncMock,
            side_effect=ClaimNotFoundError("not found"),
        ):
            with pytest.raises(ClaimNotFoundError):
                await service.get_claim(claim_id)

    @pytest.mark.asyncio()
    async def test_get_status_returns_status_string(
        self, mock_session: AsyncMock, claim_orm_factory
    ) -> None:
        service = ClaimService(mock_session)
        claim_id = uuid4()
        orm = claim_orm_factory(status="PENDING_REVIEW")

        with patch.object(
            service._repo, "get_by_id", new_callable=AsyncMock, return_value=orm
        ):
            status = await service.get_status(claim_id)

        assert status == "PENDING_REVIEW"


class TestClaimServiceListClaims:
    """Tests for ClaimService.list_claims pagination enforcement."""

    @pytest.mark.asyncio()
    async def test_list_claims_enforces_max_100_limit(
        self, mock_session: AsyncMock
    ) -> None:
        service = ClaimService(mock_session)

        with patch.object(
            service._repo,
            "list_by_insurer",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_list:
            await service.list_claims("INS001", limit=999)

        call_args = mock_list.call_args
        # positional arg at index 1 is limit
        effective_limit = call_args[0][1] if call_args[0] else call_args[1].get("limit")
        assert effective_limit == 100
