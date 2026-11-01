"""Verification and raw ingestion models."""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class VerificationStatus(str, Enum):
    """Status classification for endpoint verification."""
    WORKING = "WORKING"                  # Successful HTTP 200 with usable job postings
    EMPTY = "EMPTY"                      # Successful HTTP 200 but 0 job postings returned
    CONFIG_REQUIRED = "CONFIG_REQUIRED"  # Missing required employer board slug or tenant configuration
    AUTH_REQUIRED = "AUTH_REQUIRED"      # Missing or invalid API key, bearer token, or basic auth
    RATE_LIMITED = "RATE_LIMITED"        # HTTP 429 Too Many Requests
    RESTRICTED = "RESTRICTED"            # HTTP 403 Forbidden / Cloudflare / CAPTCHA / IP blocked
    FAILED = "FAILED"                    # HTTP 4xx, 5xx, or network failure / parse error
    UNVERIFIED = "UNVERIFIED"            # Not yet evaluated


class VerificationResult(BaseModel):
    """Result of verifying an API endpoint."""
    source: str
    status: VerificationStatus
    http_status: Optional[int] = None
    job_count: Optional[int] = None
    endpoint_url: Optional[str] = None
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    error_message: Optional[str] = None
    notes: Optional[str] = None
    board_slug: Optional[str] = None
    sample_jobs: List[Dict[str, Any]] = Field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            "source": self.source,
            "status": self.status.value,
            "http_status": self.http_status,
            "job_count": self.job_count,
            "endpoint_url": self.endpoint_url,
            "checked_at": self.checked_at.isoformat(),
            "error_message": self.error_message,
            "notes": self.notes,
            "board_slug": self.board_slug,
        }


class RawPayload(BaseModel):
    """Immutable bronze layer wrapper for raw API responses."""
    source: str
    run_id: str
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_url: str
    http_status: int
    headers: Dict[str, str] = Field(default_factory=dict)
    data: Any
    metadata: Dict[str, Any] = Field(default_factory=dict)

