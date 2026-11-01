"""Greenhouse Job Board API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import UnifiedJobPosting, WorkplaceType
from jobmarket.normalization.currency import parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class GreenhouseAdapter(BaseAdapter):
    """Adapter for Greenhouse public board API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["greenhouse"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        content_html = raw_item.get("content", "")
        description = clean_html_text(content_html)

        loc_data = raw_item.get("location") or {}
        location_name = loc_data.get("name") if isinstance(loc_data, dict) else str(loc_data)

        # Detect workplace type
        workplace, is_wp_inferred = normalize_workplace_type(location_name)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employment_type"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        # Skills & Salary
        skills = extract_skills(f"{title} {description or ''}")
        s_min, s_max, s_curr = parse_salary_range(description)

        posted_at = parse_iso_datetime(raw_item.get("updated_at"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Greenhouse Employer",
            job_title=title,
            job_description=description,
            location=location_name,
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=s_min,
            salary_max=s_max,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("absolute_url"),
            application_url=raw_item.get("absolute_url"),
            source_metadata={"greenhouse_id": raw_item.get("id"), "internal_job_id": raw_item.get("internal_job_id")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

