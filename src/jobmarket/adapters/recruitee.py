"""Recruitee Careers API adapter."""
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


class RecruiteeAdapter(BaseAdapter):
    """Adapter for Recruitee careers API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["recruitee"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        company = board_slug or os.getenv("RECRUITEE_COMPANY", settings.recruitee_company)
        if not company:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes="Recruitee requires a company subdomain slug (set RECRUITEE_COMPANY or in boards.json)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("offers", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        location = raw_item.get("location")
        country = raw_item.get("country_code")
        raw_remote = raw_item.get("remote", False)

        workplace, is_wp_inferred = normalize_workplace_type(location, is_remote=raw_remote)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employment_type_code"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("published_at"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Recruitee Employer",
            job_title=title,
            job_description=description,
            location=location,
            country=country,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("careers_url"),
            application_url=raw_item.get("careers_apply_url") or raw_item.get("careers_url"),
            source_metadata={"slug": raw_item.get("slug"), "department": raw_item.get("department")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

