"""Rippling ATS Board API adapter."""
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


class RipplingAdapter(BaseAdapter):
    """Adapter for Rippling Recruiting job board."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["rippling"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        company = board_slug or os.getenv("RIPPLING_COMPANY", settings.rippling_company)
        if not company:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes="Rippling requires a company slug (set RIPPLING_COMPANY or in boards.json)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, list):
            return raw_data
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", []) or raw_data.get("postings", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("name", "") or raw_item.get("title", "")
        title = title.strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        location = raw_item.get("location")
        workplace, is_wp_inferred = normalize_workplace_type(location)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employmentType"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("created_at") or raw_item.get("createdAt"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Rippling Employer",
            job_title=title,
            job_description=description,
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("url"),
            application_url=raw_item.get("applyUrl") or raw_item.get("url"),
            source_metadata={"department": raw_item.get("department")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

