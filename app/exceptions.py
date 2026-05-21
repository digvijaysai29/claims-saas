"""Typed custom exceptions for the Claims SaaS application.

All exceptions inherit from ``ClaimsSaaSError`` so callers can catch the
base class for broad handling or the specific subclass for fine-grained logic.
"""


class ClaimsSaaSError(Exception):
    """Base exception for all Claims SaaS errors."""


class ClaimNotFoundError(ClaimsSaaSError):
    """Raised when a claim cannot be found by the given identifier."""


class PolicyNotFoundError(ClaimsSaaSError):
    """Raised when a policy cannot be found by policy_number."""


class DocumentUploadError(ClaimsSaaSError):
    """Raised when a document fails to upload to S3."""


class SarvamExtractionError(ClaimsSaaSError):
    """Raised when the Sarvam Vision/LLM API returns an error or bad payload."""


class BedrockFallbackError(ClaimsSaaSError):
    """Raised when the AWS Bedrock fallback call fails."""


class AgentViolationError(ClaimsSaaSError):
    """Raised when an agent attempts an action that violates IRDAI compliance rules.

    Example: RecommendationAgent trying to set status APPROVED without human review.
    """


class ConfigError(ClaimsSaaSError):
    """Raised when a critical configuration constraint is violated at startup.

    Example: AWS_REGION is not ap-south-1.
    """


class AuditWriteError(ClaimsSaaSError):
    """Raised when writing to the immutable audit log fails."""


class ReviewDecisionError(ClaimsSaaSError):
    """Raised when a human review decision is invalid or violates business rules."""
