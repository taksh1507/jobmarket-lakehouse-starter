"""BambooHR Applicant Tracking API adapter."""
import base64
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


class BambooHRAdapter(BaseAdapter):
    """Adapter for BambooHR ATS API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["bamboohr"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        company = board_slug or os.getenv("BAMBOOHR_COMPANY", settings.bamboohr_company)
        key = os.getenv("BAMBOOHR_API_KEY", settings.bamboohr_api_key)

        if not company:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes="BambooHR requires company subdomain (set BAMBOOHR_COMPANY or in boards.json)",
                endpoint_url=self.meta.endpoint_template
            )

        if not key:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="BambooHR requires an API key for Basic Auth (set BAMBOOHR_API_KEY in environment)",
                endpoint_url=self.build_url(company)
            )

        return None

    def get_headers(self) -> Dict[str, str]:
        headers = super().get_headers()
        key = os.getenv("BAMBOOHR_API_KEY", settings.bamboohr_api_key)
        if key:
            # BambooHR uses API key as username with arbitrary password
            auth_str = f"{key}:x"
            encoded = base64.b64encode(auth_str.encode()).decode()
            headers["Authorization"] = f"Basic {encoded}"
        return headers

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, list):
            return raw_data
        if isinstance(raw_data, dict):
            return raw_data.get("jobOpenings", []) or raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("jobOpeningName", "") or raw_item.get("title", "")
        title = title.strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        location_info = raw_item.get("location") or {}
        location_city = location_info.get("city") if isinstance(location_info, dict) else str(location_info)

        workplace, is_wp_inferred = normalize_workplace_type(location_city)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employmentStatus"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("dateCreated"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "BambooHR Employer",
            job_title=title,
            job_description=description,
            location=location_city,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("applyUrl"),
            application_url=raw_item.get("applyUrl"),
            source_metadata={"department": raw_item.get("department")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

