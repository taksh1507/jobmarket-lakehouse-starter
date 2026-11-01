"""Breezy HR Feed API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.normalization.currency import parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class BreezyAdapter(BaseAdapter):
    """Adapter for Breezy HR JSON feed."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["breezy"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, list):
            return raw_data
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id") or raw_item.get("friendly_id") or "")
        title = raw_item.get("name", "").strip() or "Untitled Position"

        company_info = raw_item.get("company") or {}
        comp_name = company_info.get("name") if isinstance(company_info, dict) else company_name

        location_info = raw_item.get("location") or {}
        loc_name = location_info.get("name") if isinstance(location_info, dict) else str(location_info)
        is_remote = location_info.get("is_remote", False) if isinstance(location_info, dict) else False

        type_info = raw_item.get("type") or {}
        raw_type = type_info.get("name") if isinstance(type_info, dict) else str(type_info)

        workplace, is_wp_inferred = normalize_workplace_type(loc_name, is_remote=is_remote)
        emp_type, is_emp_inferred = normalize_employment_type(raw_type)
        exp_level, is_exp_inferred = infer_experience_level(title)

        # Salary
        salary_info = raw_item.get("salary") or {}
        s_min, s_max, s_curr = None, None, None
        if isinstance(salary_info, dict):
            s_min = salary_info.get("min")
            s_max = salary_info.get("max")
            s_curr = salary_info.get("currency")
        elif isinstance(salary_info, str):
            s_min, s_max, s_curr = parse_salary_range(salary_info)

        skills = extract_skills(title)
        posted_at = parse_iso_datetime(raw_item.get("published_date"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name or "Breezy Employer",
            job_title=title,
            job_description=None,
            location=loc_name,
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=float(s_min) if s_min is not None else None,
            salary_max=float(s_max) if s_max is not None else None,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("url"),
            application_url=raw_item.get("url"),
            source_metadata={"breezy_id": raw_item.get("id"), "department": raw_item.get("department")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

