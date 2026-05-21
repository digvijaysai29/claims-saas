"""ExtractionAgent: structured field extraction via Sarvam-M with Bedrock fallback."""

import json

import structlog
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.exceptions import SarvamExtractionError
from app.infra.db.repositories.claim_repo import ClaimRepository
from app.infra.llm.bedrock_client import BedrockClient
from app.infra.llm.sarvam_client import SarvamLLMClient

logger = structlog.get_logger(__name__)

_SYSTEM = (
    "You are a medical claims extraction specialist. "
    "Extract structured fields from the provided OCR text as JSON."
)
_EXTRACT_PROMPT_TEMPLATE = """
Extract the following fields from the claim documents OCR text.
Return ONLY valid JSON with these keys:
diagnosis_code, hospital_name, admission_date, discharge_date,
total_billed, itemised_charges (list), discharge_summary_present (bool),
treating_doctor, procedure_codes (list).

OCR TEXT:
{ocr_text}
"""


class ExtractionOutput(BaseModel):
    """Validated extraction output schema."""

    diagnosis_code: str = ""
    hospital_name: str = ""
    admission_date: str = ""
    discharge_date: str = ""
    total_billed: float = 0.0
    itemised_charges: list[dict] = []
    discharge_summary_present: bool = False
    treating_doctor: str = ""
    procedure_codes: list[str] = []


class ExtractionAgent(BaseAgent):
    """Runs structured extraction on aggregated OCR text from all claim documents."""

    name = "ExtractionAgent"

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
        self._claim_repo = ClaimRepository(session)

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Extract structured fields; Bedrock fallback on Sarvam failure."""
        from uuid import UUID  # noqa: PLC0415

        claim_id = UUID(agent_input.claim_id)
        reasoning: list[str] = []
        ocr_text = _collect_ocr_text(agent_input.state)
        reasoning.append(f"[{self.name}] Aggregated OCR text length: {len(ocr_text)} chars")

        extracted = await self._try_extract_sarvam(ocr_text, reasoning)
        if extracted is None:
            extracted = await self._try_extract_bedrock(ocr_text, reasoning)

        output = extracted.model_dump() if extracted else {}
        reasoning.append(f"[{self.name}] Extraction complete; fields: {list(output.keys())}")
        return AgentResult(success=extracted is not None, reasoning_chain=reasoning, output=output)

    async def _try_extract_sarvam(
        self, ocr_text: str, reasoning: list[str]
    ) -> ExtractionOutput | None:
        """Attempt extraction via Sarvam; return None on failure."""
        try:
            prompt = _EXTRACT_PROMPT_TEMPLATE.format(ocr_text=ocr_text[:8000])
            raw = await SarvamLLMClient.complete(prompt=prompt, system=_SYSTEM)
            return _parse_extraction(raw, reasoning, source="Sarvam")
        except SarvamExtractionError as exc:
            reasoning.append(f"[{self.name}] Sarvam failed ({exc}); falling back to Bedrock")
            return None

    async def _try_extract_bedrock(
        self, ocr_text: str, reasoning: list[str]
    ) -> ExtractionOutput | None:
        """Attempt extraction via Bedrock fallback."""
        prompt = _EXTRACT_PROMPT_TEMPLATE.format(ocr_text=ocr_text[:8000])
        raw = await self._bedrock.complete(prompt=prompt, system=_SYSTEM)
        return _parse_extraction(raw, reasoning, source="Bedrock")


def _collect_ocr_text(state: dict) -> str:
    """Flatten all extracted document fields into a single text blob."""
    docs = state.get("extracted_documents", [])
    parts = []
    for doc in docs:
        fields = doc.get("fields", {})
        parts.append(str(fields))
    return "\n\n".join(parts) if parts else str(state)


def _parse_extraction(
    raw: str, reasoning: list[str], source: str
) -> ExtractionOutput | None:
    """Parse LLM JSON output into ExtractionOutput."""
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        data = json.loads(raw[start:end])
        output = ExtractionOutput(**data)
        reasoning.append(f"[ExtractionAgent] Parsed output from {source} successfully")
        return output
    except (json.JSONDecodeError, ValidationError) as exc:
        reasoning.append(f"[ExtractionAgent] Parse failed from {source}: {exc}")
        return None
