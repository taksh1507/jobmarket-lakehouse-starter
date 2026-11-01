"""Ashby Job Board API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.normalization.currency import parse_currency, parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class AshbyAdapter(BaseAdapter):
    """Adapter for Ashby ATS public job board API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["ashby"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("descriptionHtml") or raw_item.get("descriptionPlain"))

        location = raw_item.get("location")
        is_remote = raw_item.get("isRemote", False)
        workplace, is_wp_inferred = normalize_workplace_type(location, is_remote=is_remote)
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employmentType"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        # Compensation
        comp = raw_item.get("compensation") or {}
        summary = comp.get("compensationSummary")
        s_min, s_max, s_curr = None, None, None
        if summary:
            s_min, s_max, s_curr = parse_salary_range(summary)
        elif description:
            s_min, s_max, s_curr = parse_salary_range(description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("publishedAt"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Ashby Employer",
            job_title=title,
            job_description=description,
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=s_min,
            salary_max=s_max,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("jobUrl"),
            application_url=raw_item.get("applyUrl") or raw_item.get("jobUrl"),
            source_metadata={"ashby_id": raw_item.get("id"), "department": raw_item.get("department")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

