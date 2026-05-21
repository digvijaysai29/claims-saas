"""S3 client locked to ap-south-1 for IRDAI data-residency compliance."""

from uuid import UUID

import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.exceptions import DocumentUploadError

logger = structlog.get_logger(__name__)

_RETRY_KWARGS = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)


class S3Client:
    """Async wrapper around boto3 S3 for document storage.

    All operations are locked to ``ap-south-1`` to satisfy IRDAI
    data-residency requirements.
    """

    def __init__(self) -> None:
        """Build the boto3 S3 client."""
        import boto3  # noqa: PLC0415

        settings = get_settings()
        self._bucket = settings.CLAIMS_DOCS_BUCKET
        self._client = boto3.client(
            "s3",
            region_name=settings.AWS_REGION,
        )
        logger.info("s3.client.initialized", bucket=self._bucket)

    @retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
    async def upload(
        self, claim_id: UUID, file_name: str, file_bytes: bytes, mime_type: str
    ) -> str:
        """Upload a document and return its S3 key.

        Args:
            claim_id: Owning claim UUID (used as prefix).
            file_name: Original file name.
            file_bytes: File content.
            mime_type: MIME type for Content-Type header.

        Returns:
            The S3 object key.

        Raises:
            DocumentUploadError: On S3 API failure.
        """
        import asyncio  # noqa: PLC0415

        key = f"claims/{claim_id}/{file_name}"
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: self._client.put_object(
                    Bucket=self._bucket,
                    Key=key,
                    Body=file_bytes,
                    ContentType=mime_type,
                    ServerSideEncryption="AES256",
                ),
            )
        except Exception as exc:
            raise DocumentUploadError(f"S3 upload failed for {key}: {exc}") from exc
        logger.info("s3.upload.done", key=key)
        return key

    @retry(**_RETRY_KWARGS)  # type: ignore[arg-type]
    async def download(self, s3_key: str) -> bytes:
        """Download an object by key and return its bytes."""
        import asyncio  # noqa: PLC0415

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self._client.get_object(Bucket=self._bucket, Key=s3_key),
        )
        return response["Body"].read()

    async def presign_url(self, s3_key: str, expiry_seconds: int = 3600) -> str:
        """Generate a pre-signed GET URL for a document."""
        import asyncio  # noqa: PLC0415

        loop = asyncio.get_event_loop()
        url: str = await loop.run_in_executor(
            None,
            lambda: self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": s3_key},
                ExpiresIn=expiry_seconds,
            ),
        )
        return url
