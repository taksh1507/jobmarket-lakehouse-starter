"""Jooble Job Search API adapter."""
import os
import uuid
from typing import Any, Dict, List, Optional
import httpx
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.config.settings import settings
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import RawPayload, VerificationResult, VerificationStatus
from jobmarket.normalization.currency import parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class JoobleAdapter(BaseAdapter):
    """Adapter for Jooble search REST API (POST request)."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["jooble"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        key = os.getenv("JOOBLE_API_KEY", settings.jooble_api_key)
        if not key:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="Jooble requires an API key in URL path (set JOOBLE_API_KEY in environment)",
                endpoint_url="https://jooble.org/api/{api_key}"
            )
        return None

    def build_url(self, board_slug: Optional[str] = None) -> str:
        key = os.getenv("JOOBLE_API_KEY", settings.jooble_api_key) or "API_KEY"
        return f"https://jooble.org/api/{key}"

    async def fetch_raw(self, client: httpx.AsyncClient, board_slug: Optional[str] = None) -> RawPayload:
        url = self.build_url(board_slug)
        headers = self.get_headers()
        run_id = uuid.uuid4().hex[:12]
        payload = {"keywords": "data engineer", "page": 1}

        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()

        return RawPayload(
            source=self.name,
            run_id=run_id,
            request_url=url,
            http_status=response.status_code,
            headers=dict(response.headers),
            data=response.json(),
            metadata={"payload": payload}
        )

    async def verify(self, client: httpx.AsyncClient, board_slug: Optional[str] = None) -> VerificationResult:
        pre = self.check_prerequisites(board_slug)
        if pre:
            return pre

        url = self.build_url(board_slug)
        headers = self.get_headers()
        payload = {"keywords": "data engineer", "page": 1}

        try:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code == 401 or response.status_code == 403:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.AUTH_REQUIRED,
                    http_status=response.status_code,
                    endpoint_url=url,
                    error_message=f"HTTP {response.status_code}: Invalid or unauthorized Jooble API key"
                )
            if response.status_code >= 400:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.FAILED,
                    http_status=response.status_code,
                    endpoint_url=url,
                    error_message=f"HTTP {response.status_code} error response"
                )

            data = response.json()
            jobs = self.parse_jobs(data)
            if not jobs:
                return VerificationResult(
                    source=self.name,
                    status=VerificationStatus.EMPTY,
                    http_status=response.status_code,
                    job_count=0,
                    endpoint_url=url
                )

            sample_norm = [self.normalize_job(jobs[0]).get_silver_record()]
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.WORKING,
                http_status=response.status_code,
                job_count=len(jobs),
                endpoint_url=url,
                sample_jobs=sample_norm
            )
        except Exception as exc:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.FAILED,
                endpoint_url=url,
                error_message=str(exc)
            )

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        comp_name = raw_item.get("company") or company_name or "Jooble Employer"
        description = clean_html_text(raw_item.get("snippet"))

        location = raw_item.get("location")
        workplace, is_wp_inferred = normalize_workplace_type(location)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("type"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        s_min, s_max, s_curr = parse_salary_range(raw_item.get("salary"))
        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("updated"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name,
            job_title=title,
            job_description=description,
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=s_min,
            salary_max=s_max,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("link"),
            application_url=raw_item.get("link"),
            source_metadata={"source_name": raw_item.get("source")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

