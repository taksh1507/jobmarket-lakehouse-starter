"""Lever Postings API adapter."""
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


class LeverAdapter(BaseAdapter):
    """Adapter for Lever public postings API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["lever"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, list):
            return raw_data
        if isinstance(raw_data, dict):
            return raw_data.get("data", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("text", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("descriptionPlain") or raw_item.get("description"))

        cats = raw_item.get("categories") or {}
        location = cats.get("location")
        commitment = cats.get("commitment")
        raw_workplace = raw_item.get("workplaceType")

        workplace, is_wp_inferred = normalize_workplace_type(raw_workplace or location)
        emp_type, is_emp_inferred = normalize_employment_type(commitment)
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        # Salary range
        salary_range = raw_item.get("salaryRange") or {}
        s_min = salary_range.get("min")
        s_max = salary_range.get("max")
        s_curr = parse_currency(salary_range.get("currency"))

        if s_min is None and description:
            s_min, s_max, s_curr = parse_salary_range(description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("createdAt"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Lever Employer",
            job_title=title,
            job_description=description,
            location=location,
            country=raw_item.get("country"),
            employment_type=emp_type,
            workplace_type=workplace,
            salary_min=float(s_min) if s_min is not None else None,
            salary_max=float(s_max) if s_max is not None else None,
            salary_currency=s_curr,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("hostedUrl"),
            application_url=raw_item.get("applyUrl"),
            source_metadata={"lever_id": raw_item.get("id"), "categories": cats},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

