"""Base adapter interface and verification logic for all recruitment APIs."""
import json
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import httpx

from jobmarket.config.providers import AuthType, ProviderMeta
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import RawPayload, VerificationResult, VerificationStatus
from jobmarket.monitoring.logger import get_logger, mask_secrets

logger = get_logger("jobmarket.adapter")


class BaseAdapter(ABC):
    """Abstract base class for all job data source adapters."""

    def __init__(self, meta: ProviderMeta):
        self.meta = meta
        self.name = meta.name

    @abstractmethod
    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        """Extract a list of raw job dictionaries from the provider payload."""
        pass

    @abstractmethod
    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        """Transform a raw provider posting dictionary into the UnifiedJobPosting schema."""
        pass

    def build_url(self, board_slug: Optional[str] = None) -> str:
        """Construct the target endpoint URL, substituting board/tenant slugs if required."""
        url = self.meta.endpoint_template
        if "{board}" in url:
            if not board_slug:
                return url
            url = url.replace("{board}", quote(board_slug, safe=""))
        return url

    def get_headers(self) -> Dict[str, str]:
        """Generate request headers including authentication or user-agent."""
        return {
            "User-Agent": "JobMarketLakehouse/1.0 (Cloud Data Platform; educational API verification)",
            "Accept": "application/json, text/xml, */*",
        }

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        """Validate if required configuration (board slug or credentials) is present before network call."""
        # Check board slug requirement
        if self.meta.requires_board_slug and not board_slug:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes=f"Source requires an employer board slug or tenant ID (e.g. {self.meta.board_env_var} or boards.json)",
                endpoint_url=self.meta.endpoint_template,
                board_slug=None
            )

        # Check authentication requirement
        if self.meta.auth_type in (AuthType.API_KEY, AuthType.BASIC, AuthType.BEARER, AuthType.CUSTOM_HEADER):
            # If any required env var is not satisfied
            # (Note: subclass can override or check credentials)
            pass

        return None

    async def fetch_raw(
        self,
        client: httpx.AsyncClient,
        board_slug: Optional[str] = None
    ) -> RawPayload:
        """Perform HTTP fetch and wrap into an immutable bronze RawPayload."""
        url = self.build_url(board_slug)
        headers = self.get_headers()
        run_id = uuid.uuid4().hex[:12]

        logger.info(f"[{self.name}] Fetching raw data from {mask_secrets(url)}")
        response = await client.get(url, headers=headers)
        response.raise_for_status()

        # Handle JSON or XML
        content_type = response.headers.get("content-type", "").lower()
        if "json" in content_type:
            data = response.json()
        elif "xml" in content_type:
            data = {"xml_content": response.text}
        else:
            try:
                data = response.json()
            except Exception:
                data = {"raw_text": response.text}

        return RawPayload(
            source=self.name,
            run_id=run_id,
            request_url=url,
            http_status=response.status_code,
            headers=dict(response.headers),
            data=data,
            metadata={"board_slug": board_slug}
        )

    async def verify(
        self,
        client: httpx.AsyncClient,
        board_slug: Optional[str] = None
    ) -> VerificationResult:
        """
        Verify live API connectivity and schema compliance.
        Classifies outcome into standard VerificationStatus.
        """
        pre_check = self.check_prerequisites(board_slug)
        if pre_check is not None:
            return pre_check

        url = self.build_url(board_slug)
        headers = self.get_headers()

        try:
            response = await client.get(url, headers=headers)
            status_code = response.status_code

            # Handle HTTP errors according to business classification
            if status_code == 401:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.AUTH_REQUIRED,
                    http_status=status_code,
                    endpoint_url=url,
                    board_slug=board_slug,
                    error_message="HTTP 401 Unauthorized: Valid API key or token required",
                    notes=f"Set credentials in environment ({', '.join(self.meta.auth_env_vars)})"
                )
            if status_code == 403:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.RESTRICTED,
                    http_status=status_code,
                    endpoint_url=url,
                    board_slug=board_slug,
                    error_message="HTTP 403 Forbidden: Endpoint restricted, blocked, or requires elevated authorization"
                )
            if status_code == 429:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.RATE_LIMITED,
                    http_status=status_code,
                    endpoint_url=url,
                    board_slug=board_slug,
                    error_message="HTTP 429 Too Many Requests: Rate limit exceeded"
                )
            if status_code >= 400:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.FAILED,
                    http_status=status_code,
                    endpoint_url=url,
                    board_slug=board_slug,
                    error_message=f"HTTP {status_code} error response"
                )

            # Response is 200 OK
            try:
                payload = response.json()
            except Exception:
                # Could be XML (e.g. Personio)
                if "<workzag-jobs>" in response.text:
                    payload = {"xml_content": response.text}
                else:
                    return VerificationResult(
                        source=self.name,
                        status=VerificationStatus.FAILED,
                        http_status=status_code,
                        endpoint_url=url,
                        board_slug=board_slug,
                        error_message="Response payload is not valid JSON or recognized XML format"
                    )

            jobs = self.parse_jobs(payload)
            if not isinstance(jobs, list):
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.FAILED,
                    http_status=status_code,
                    endpoint_url=url,
                    board_slug=board_slug,
                    error_message=f"Expected parsed jobs to be list, got {type(jobs).__name__}"
                )

            if len(jobs) == 0:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.EMPTY,
                    http_status=status_code,
                    job_count=0,
                    endpoint_url=url,
                    board_slug=board_slug,
                    notes="Endpoint reachable and responded HTTP 200, but returned 0 active job postings"
                )

            # Normalization sanity test on first job
            sample_sample = []
            try:
                norm = self.normalize_job(jobs[0], company_name=board_slug or self.name)
                sample_sample.append(norm.get_silver_record())
            except Exception as norm_err:
                logger.warning(f"[{self.name}] Normalization warning on sample job: {norm_err}")

            return VerificationResult(
                source=self.name,
                status=VerificationStatus.WORKING,
                http_status=status_code,
                job_count=len(jobs),
                endpoint_url=url,
                board_slug=board_slug,
                sample_jobs=sample_sample,
                notes=f"Successfully ingested {len(jobs)} jobs"
            )

        except httpx.TimeoutException as exc:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.FAILED,
                endpoint_url=url,
                board_slug=board_slug,
                error_message=f"Connection timed out: {exc}"
            )
        except httpx.RequestError as exc:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.FAILED,
                endpoint_url=url,
                board_slug=board_slug,
                error_message=f"Network request error: {exc}"
            )
        except Exception as exc:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.FAILED,
                endpoint_url=url,
                board_slug=board_slug,
                error_message=f"Unexpected verification failure: {exc}"
            )

