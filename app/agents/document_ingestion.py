"""DocumentIngestionAgent: download from URL or S3, OCR via Sarvam Vision."""

import ipaddress
import urllib.parse

import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.infra.db.repositories.claim_repo import ClaimRepository
from app.infra.db.repositories.document_repo import DocumentRepository
from app.infra.llm.sarvam_client import SarvamVisionClient
from app.infra.s3 import S3Client

logger = structlog.get_logger(__name__)


class DocumentIngestionAgent(BaseAgent):
    """Downloads claim documents from S3 and extracts fields via Sarvam Vision OCR."""

    name = "DocumentIngestionAgent"

    def __init__(
        self,
        session: AsyncSession,
        s3_client: S3Client | None = None,
        vision_client: SarvamVisionClient | None = None,
    ) -> None:
        """Initialise with optional injected clients for testing."""
        super().__init__(session)
        self._s3 = s3_client or S3Client()
        self._vision = vision_client or SarvamVisionClient()
        self._claim_repo = ClaimRepository(session)
        self._doc_repo = DocumentRepository(session)

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Download documents via URL or S3, OCR each via Sarvam Vision."""
        from uuid import UUID  # noqa: PLC0415

        claim_id = UUID(agent_input.claim_id)
        reasoning: list[str] = []
        reasoning.append(f"[{self.name}] Starting document ingestion for claim {claim_id}")
        await self._claim_repo.update_status(claim_id, "INGESTING")
        reasoning.append(f"[{self.name}] Claim status set to INGESTING")

        document_url = agent_input.state.get("document_url")
        if document_url:
            return await self._ingest_from_url(claim_id, str(document_url), reasoning)

        docs = await self._doc_repo.list_for_claim(claim_id)
        reasoning.append(f"[{self.name}] Found {len(docs)} document(s) to process via S3")

        extracted_all: list[dict] = []
        for doc in docs:
            reasoning.append(f"[{self.name}] Downloading {doc.file_name} from S3")
            await self._doc_repo.update_ocr_status(doc.id, "PROCESSING", {})
            file_bytes = await self._s3.download(doc.s3_key)
            extracted = await self._vision.extract(file_bytes, doc.mime_type)
            await self._doc_repo.update_ocr_status(doc.id, "COMPLETED", extracted)
            extracted_all.append({"doc_id": str(doc.id), "fields": extracted})
            reasoning.append(
                f"[{self.name}] OCR complete for {doc.file_name}: "
                f"{len(extracted)} fields extracted"
            )

        await self._claim_repo.update_status(claim_id, "EXTRACTED")
        reasoning.append(f"[{self.name}] All documents processed; status → EXTRACTED")
        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={"extracted_documents": extracted_all},
        )

    async def _ingest_from_url(
        self, claim_id: object, url: str, reasoning: list[str]
    ) -> AgentResult:
        """Download document from a public URL and run Sarvam Vision OCR."""
        _validate_document_url(url)
        reasoning.append(f"[{self.name}] Fetching document from URL: {url}")
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                resp = await client.get(url)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            return AgentResult(
                success=False,
                reasoning_chain=reasoning + [f"[{self.name}] URL fetch failed: {exc}"],
                output={},
                error=str(exc),
            )

        mime_type = resp.headers.get("content-type", "application/octet-stream").split(";")[0].strip()
        file_bytes = resp.content
        reasoning.append(
            f"[{self.name}] Downloaded {len(file_bytes):,} bytes; mime_type={mime_type}"
        )

        extracted = await self._vision.extract(file_bytes, mime_type)
        reasoning.append(
            f"[{self.name}] Sarvam Vision OCR complete: {len(extracted)} field(s) extracted"
        )

        await self._claim_repo.update_status(claim_id, "EXTRACTED")  # type: ignore[arg-type]
        reasoning.append(f"[{self.name}] Status → EXTRACTED")
        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={"extracted_documents": [{"doc_id": "url_document", "fields": extracted}]},
        )


def _validate_document_url(url: str) -> None:
    """Reject private IPs and non-http(s) schemes to prevent SSRF."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Only http/https URLs allowed; got '{parsed.scheme}'")
    hostname = parsed.hostname or ""
    try:
        addr = ipaddress.ip_address(hostname)
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
            raise ValueError(f"Private/reserved IP addresses are not permitted: {hostname}")
    except ValueError as exc:
        if "is not a valid IP" not in str(exc):
            raise
