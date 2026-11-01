"""Teamtailor API adapter."""
import os
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.config.settings import settings
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import VerificationResult, VerificationStatus
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class TeamtailorAdapter(BaseAdapter):
    """Adapter for Teamtailor JSON-API REST endpoint."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["teamtailor"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        token = os.getenv("TEAMTAILOR_API_KEY", settings.teamtailor_api_key)
        if not token:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="Teamtailor requires an API token (set TEAMTAILOR_API_KEY in environment)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def get_headers(self) -> Dict[str, str]:
        headers = super().get_headers()
        token = os.getenv("TEAMTAILOR_API_KEY", settings.teamtailor_api_key)
        if token:
            headers["Authorization"] = f"Token token={token}"
            headers["X-Api-Version"] = "20240404"
        return headers

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        # Teamtailor uses JSON:API format (data array of resource objects)
        if isinstance(raw_data, dict):
            return raw_data.get("data", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        attrs = raw_item.get("attributes") or {}

        title = attrs.get("title", "").strip() or "Untitled Position"
        body = clean_html_text(attrs.get("body"))

        is_remote = attrs.get("remote-status") == "remote"
        workplace, is_wp_inferred = normalize_workplace_type(None, is_remote=is_remote)
        emp_type, is_emp_inferred = normalize_employment_type(attrs.get("employment-type"))
        exp_level, is_exp_inferred = infer_experience_level(title, body)

        skills = extract_skills(f"{title} {body or ''}")
        posted_at = parse_iso_datetime(attrs.get("created-at"))

        links = raw_item.get("links") or {}
        job_url = links.get("careersite-job-url")

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Teamtailor Employer",
            job_title=title,
            job_description=body,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=job_url,
            application_url=links.get("careersite-job-apply-url") or job_url,
            source_metadata={"teamtailor_type": raw_item.get("type"), "tags": attrs.get("tags")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

