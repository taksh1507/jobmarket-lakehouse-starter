"""USAJOBS Search API adapter."""
import os
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.config.settings import settings
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import VerificationResult, VerificationStatus
from jobmarket.normalization.currency import parse_currency
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class USAJobsAdapter(BaseAdapter):
    """Adapter for official US Government USAJOBS Search API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["usajobs"])

    def check_prerequisites(self, board_slug: Optional[str] = None) -> Optional[VerificationResult]:
        key = os.getenv("USAJOBS_API_KEY", settings.usajobs_api_key)
        email = os.getenv("USAJOBS_EMAIL", settings.usajobs_email)

        if not key or not email:
            return VerificationResult(
                source=self.name,
                status=VerificationStatus.AUTH_REQUIRED,
                notes="USAJOBS requires developer key and email user-agent (set USAJOBS_API_KEY and USAJOBS_EMAIL)",
                endpoint_url=self.meta.endpoint_template
            )
        return None

    def get_headers(self) -> Dict[str, str]:
        headers = super().get_headers()
        key = os.getenv("USAJOBS_API_KEY", settings.usajobs_api_key)
        email = os.getenv("USAJOBS_EMAIL", settings.usajobs_email)
        if key:
            headers["Authorization-Key"] = key
        if email:
            headers["User-Agent"] = email
        return headers

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            sr = raw_data.get("SearchResult", {})
            return sr.get("SearchResultItems", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        desc = raw_item.get("MatchedObjectDescriptor") or {}
        job_id = str(raw_item.get("MatchedObjectId") or desc.get("PositionID") or "")
        title = desc.get("PositionTitle", "").strip() or "Untitled Position"
        comp_name = desc.get("OrganizationName") or company_name or "US Federal Government"
        description = clean_html_text(desc.get("UserArea", {}).get("Details", {}).get("JobSummary"))

        loc_list = desc.get("PositionLocation", [])
        location_str = loc_list[0].get("LocationName") if loc_list else None

        workplace, is_wp_inferred = normalize_workplace_type(location_str)
        emp_type, is_emp_inferred = normalize_employment_type(desc.get("PositionSchedule", [{}])[0].get("Name"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        # Remuneration / Salary
        rem = desc.get("PositionRemuneration", [{}])[0]
        s_min = rem.get("MinimumRange")
        s_max = rem.get("MaximumRange")
        s_curr = parse_currency(rem.get("Description")) or "USD"

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(desc.get("PublicationStartDate"))

        job_url = desc.get("PositionURI")

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name,
            job_title=title,
            job_description=description,
            location=location_str,
            country="US",
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=float(s_min) if s_min is not None else None,
            salary_max=float(s_max) if s_max is not None else None,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=job_url,
            application_url=desc.get("ApplyURI", [job_url])[0] if desc.get("ApplyURI") else job_url,
            source_metadata={"department": desc.get("DepartmentName")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

