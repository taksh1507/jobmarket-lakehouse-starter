"""Workday CXS Career API adapter."""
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


class WorkdayAdapter(BaseAdapter):
    """Adapter for Workday Career Experience Service (CXS) endpoints."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["workday"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        tenant = board_slug or os.getenv("WORKDAY_TENANT", settings.workday_tenant)
        site = os.getenv("WORKDAY_SITE", settings.workday_site)

        if not tenant or not site:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.CONFIG_REQUIRED,
                notes="Workday requires enterprise tenant and career site ID (set WORKDAY_TENANT and WORKDAY_SITE)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def build_url(self, board_slug: Optional[str] = None) -> str:
        tenant = board_slug or os.getenv("WORKDAY_TENANT", settings.workday_tenant) or "tenant"
        site = os.getenv("WORKDAY_SITE", settings.workday_site) or "External"
        instance = "1"
        return f"https://{tenant}.wd{instance}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobPostings", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("bulletFields", [None])[0] or raw_item.get("externalPath", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"

        location = raw_item.get("locationsText")
        raw_emp = raw_item.get("timeType")

        workplace, is_wp_inferred = normalize_workplace_type(location)
        emp_type, is_emp_inferred = normalize_employment_type(raw_emp)
        exp_level, is_exp_inferred = infer_experience_level(title)

        skills = extract_skills(title)
        posted_at = parse_iso_datetime(raw_item.get("postedOn"))

        ext_path = raw_item.get("externalPath", "")
        job_url = f"https://myworkdayjobs.com{ext_path}" if ext_path else None

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Workday Employer",
            job_title=title,
            job_description=None,
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=job_url,
            application_url=job_url,
            source_metadata={"external_path": ext_path, "bullet_fields": raw_item.get("bulletFields")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

