"""Application configuration via pydantic-settings.

All secrets are read from environment variables.  No defaults are provided for
sensitive fields so that misconfigured deployments fail fast at startup rather
than silently using placeholder values.
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.exceptions import ConfigError


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables.

    Raises :class:`~app.exceptions.ConfigError` if any IRDAI-critical
    constraint is violated (e.g. AWS_REGION outside India).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ── Database ──────────────────────────────────────────────────────────
    CLAIMS_DB_URL: str

    # ── Cache / Queue ─────────────────────────────────────────────────────
    REDIS_URL: str

    # ── Sarvam (India-hosted LLM) ─────────────────────────────────────────
    SARVAM_API_KEY: str

    # ── AWS / Bedrock ─────────────────────────────────────────────────────
    AWS_REGION: str = Field(default="ap-south-1")
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    CLAIMS_DOCS_BUCKET: str
    BEDROCK_MODEL_ID: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"

    # ── Langfuse ──────────────────────────────────────────────────────────
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"
    LANGFUSE_PUBLIC_KEY: str
    LANGFUSE_SECRET_KEY: str

    # ── JWT ───────────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"

    # ── Business rules ────────────────────────────────────────────────────
    MAX_CLAIM_AMOUNT_AUTO_APPROVE: int = 25000
    DATA_RETENTION_YEARS: int = 7

    # ── Notifications ─────────────────────────────────────────────────────
    GUPSHUP_API_KEY: str = ""
    GUPSHUP_APP_NAME: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    @field_validator("AWS_REGION")
    @classmethod
    def _enforce_india_region(cls, value: str) -> str:
        """Reject any AWS region outside India to satisfy IRDAI data-residency rules."""
        if value != "ap-south-1":
            raise ConfigError(
                f"AWS_REGION must be 'ap-south-1' for IRDAI compliance; got '{value}'."
            )
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the singleton Settings instance, cached after first construction."""
    return Settings()  # type: ignore[call-arg]
