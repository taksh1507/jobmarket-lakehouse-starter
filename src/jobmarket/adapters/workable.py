"""Workable SPI API adapter."""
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


class WorkableAdapter(BaseAdapter):
    """Adapter for Workable SPI REST API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["workable"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        token = os.getenv("WORKABLE_API_KEY", settings.workable_api_key)
        company = board_slug or os.getenv("WORKABLE_COMPANY", settings.workable_company)

        if not company:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes="Workable requires a company subdomain (set WORKABLE_COMPANY or in boards.json)",
                endpoint_url=self.meta.endpoint_template
            )

        if not token:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="Workable SPI API requires an API key (set WORKABLE_API_KEY in environment)",
                endpoint_url=self.build_url(company)
            )

        return None

    def get_headers(self) -> Dict[str, str]:
        headers = super().get_headers()
        token = os.getenv("WORKABLE_API_KEY", settings.workable_api_key)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id") or raw_item.get("shortcode") or "")
        title = raw_item.get("title", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        location_info = raw_item.get("location") or {}
        location_str = location_info.get("location_str") if isinstance(location_info, dict) else str(location_info)
        is_telecommuting = raw_item.get("telecommuting", False)

        workplace, is_wp_inferred = normalize_workplace_type(location_str, is_remote=is_telecommuting)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employment_type"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("created_at"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Workable Employer",
            job_title=title,
            job_description=description,
            location=location_str,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("url"),
            application_url=raw_item.get("application_url"),
            source_metadata={"shortcode": raw_item.get("shortcode"), "code": raw_item.get("code")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

