"""Adzuna Job Search API adapter."""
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


class AdzunaAdapter(BaseAdapter):
    """Adapter for Adzuna job search API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["adzuna"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        app_id = os.getenv("ADZUNA_APP_ID", settings.adzuna_app_id)
        app_key = os.getenv("ADZUNA_APP_KEY", settings.adzuna_app_key)

        if not app_id or not app_key:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="Adzuna requires developer credentials (set ADZUNA_APP_ID and ADZUNA_APP_KEY in environment)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def build_url(self, board_slug: Optional[str] = None) -> str:
        app_id = os.getenv("ADZUNA_APP_ID", settings.adzuna_app_id) or "APP_ID"
        app_key = os.getenv("ADZUNA_APP_KEY", settings.adzuna_app_key) or "APP_KEY"
        return f"https://api.adzuna.com/v1/api/jobs/us/search/1?app_id={app_id}&app_key={app_key}&results_per_page=10"

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("results", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        comp_info = raw_item.get("company") or {}
        comp_name = comp_info.get("display_name") if isinstance(comp_info, dict) else company_name

        location_info = raw_item.get("location") or {}
        location_name = location_info.get("display_name") if isinstance(location_info, dict) else str(location_info)

        workplace, is_wp_inferred = normalize_workplace_type(location_name)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("contract_time"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        s_min = raw_item.get("salary_min")
        s_max = raw_item.get("salary_max")
        s_curr = "USD"  # US search endpoint

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("created"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name or "Adzuna Employer",
            job_title=title,
            job_description=description,
            location=location_name,
            country="US",
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=float(s_min) if s_min is not None else None,
            salary_max=float(s_max) if s_max is not None else None,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("redirect_url"),
            application_url=raw_item.get("redirect_url"),
            source_metadata={"category": raw_item.get("category")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

