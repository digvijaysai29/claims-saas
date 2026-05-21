"""Sarvam AI clients for Vision OCR and chat completion.

Both clients are India-hosted and IRDAI-compliant for PII/claims data.
All external calls are wrapped in tenacity retry with exponential backoff.
"""

import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

import httpx

from app.config import get_settings
from app.exceptions import SarvamExtractionError

logger = structlog.get_logger(__name__)

_SARVAM_BASE = "https://api.sarvam.ai/v1"
_RETRY_KWARGS = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((httpx.HTTPError, SarvamExtractionError)),
    reraise=True,
)


def _build_headers() -> dict[str, str]:
    """Build auth headers from settings."""
    settings = get_settings()
    return {
        "api-subscription-key": settings.SARVAM_API_KEY,
        "Content-Type": "application/json",
    }


class SarvamVisionClient:
    """Client for Sarvam Vision API — document OCR and field extraction."""

    @retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
    async def extract(self, file_bytes: bytes, mime_type: str) -> dict:
        """Extract structured fields from a document image/PDF.

        Args:
            file_bytes: Raw bytes of the document file.
            mime_type: MIME type such as ``image/jpeg`` or ``application/pdf``.

        Returns:
            Parsed JSON dict of extracted fields.

        Raises:
            SarvamExtractionError: On API error or unparseable response.
        """
        import base64  # noqa: PLC0415

        encoded = base64.b64encode(file_bytes).decode()
        payload = {
            "file_content": encoded,
            "mime_type": mime_type,
            "extract_fields": True,
        }
        logger.info("sarvam.vision.extract.start", mime_type=mime_type)
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{_SARVAM_BASE}/vision/extract",
                json=payload,
                headers=_build_headers(),
            )
        if response.status_code != 200:
            raise SarvamExtractionError(
                f"Sarvam Vision returned {response.status_code}: {response.text}"
            )
        data = response.json()
        logger.info("sarvam.vision.extract.done")
        return data



class SarvamLLMClient:
    """Client for Sarvam chat completion API (sarvam-m model)."""

    @staticmethod
    @retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
    async def complete(
        prompt: str,
        system: str = "",
        max_tokens: int = 1024,
    ) -> str:
        """Send a chat completion request to Sarvam-M.

        Args:
            prompt: The user message.
            system: Optional system instruction.
            max_tokens: Maximum tokens in the response.

        Returns:
            Text content of the first completion choice.

        Raises:
            SarvamExtractionError: On API error.
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": "sarvam-m",
            "messages": messages,
            "max_tokens": max_tokens,
        }
        logger.info("sarvam.llm.complete.start", max_tokens=max_tokens)
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{_SARVAM_BASE}/chat/completions",
                json=payload,
                headers=_build_headers(),
            )
        if response.status_code != 200:
            raise SarvamExtractionError(
                f"Sarvam LLM returned {response.status_code}: {response.text}"
            )
        data = response.json()
        content: str = data["choices"][0]["message"]["content"]
        logger.info("sarvam.llm.complete.done", tokens=len(content.split()))
        return content
