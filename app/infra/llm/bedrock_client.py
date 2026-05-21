"""AWS Bedrock client — India-region-locked fallback LLM.

Raises ConfigError at instantiation if AWS_REGION is not ap-south-1, ensuring
no PII or claims data leaves India.
"""

import json

import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.exceptions import BedrockFallbackError, ConfigError

logger = structlog.get_logger(__name__)

_RETRY_KWARGS = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(BedrockFallbackError),
    reraise=True,
)


class BedrockClient:
    """Async wrapper around AWS Bedrock Runtime for Claude models.

    Raises:
        ConfigError: Immediately at construction if ``AWS_REGION != "ap-south-1"``.
    """

    def __init__(self) -> None:
        """Validate region constraint and build the boto3 client."""
        import boto3  # noqa: PLC0415

        settings = get_settings()
        if settings.AWS_REGION != "ap-south-1":
            raise ConfigError(
                f"BedrockClient requires AWS_REGION=ap-south-1 for IRDAI compliance; "
                f"got '{settings.AWS_REGION}'."
            )
        self._model_id = settings.BEDROCK_MODEL_ID
        self._client = boto3.client(
            "bedrock-runtime",
            region_name=settings.AWS_REGION,
        )
        logger.info("bedrock.client.initialized", model_id=self._model_id)

    @retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
    async def complete(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 1024,
    ) -> str:
        """Send a completion request to Bedrock Claude.

        Args:
            prompt: The user turn content.
            system: Optional system prompt.
            max_tokens: Maximum tokens in response.

        Returns:
            Completion text.

        Raises:
            BedrockFallbackError: On Bedrock API error.
        """
        import asyncio  # noqa: PLC0415

        messages = [{"role": "user", "content": prompt}]
        body: dict = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            body["system"] = system

        logger.info("bedrock.complete.start", model=self._model_id)
        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self._client.invoke_model(
                    modelId=self._model_id,
                    body=json.dumps(body),
                    contentType="application/json",
                    accept="application/json",
                ),
            )
            data = json.loads(response["body"].read())
            content: str = data["content"][0]["text"]
            logger.info("bedrock.complete.done")
            return content
        except Exception as exc:
            raise BedrockFallbackError(f"Bedrock call failed: {exc}") from exc
