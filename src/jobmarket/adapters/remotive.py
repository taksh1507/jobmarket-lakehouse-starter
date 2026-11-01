"""Remotive Remote Jobs API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import UnifiedJobPosting, WorkplaceType
from jobmarket.normalization.currency import parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class RemotiveAdapter(BaseAdapter):
    """Adapter for Remotive remote tech jobs API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["remotive"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("title", "").strip() or "Untitled Position"
        comp_name = raw_item.get("company_name") or company_name or "Remotive Employer"
        description = clean_html_text(raw_item.get("description"))

        location = raw_item.get("candidate_required_location") or "Remote"
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("job_type"))
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        # Parse salary string
        raw_salary = raw_item.get("salary")
        s_min, s_max, s_curr = parse_salary_range(raw_salary) if raw_salary else (None, None, None)

        raw_tags = raw_item.get("tags") or []
        skills = list(set(raw_tags + extract_skills(f"{title} {description or ''}")))

        posted_at = parse_iso_datetime(raw_item.get("publication_date"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name,
            job_title=title,
            job_description=description,
            location=location,
            employment_type=emp_type,
            workplace_type=WorkplaceType.REMOTE.value,  # Remotive is dedicated remote portal
            salary_min=s_min,
            salary_max=s_max,
            salary_currency=s_curr,
            required_skills=sorted(skills),
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("url"),
            application_url=raw_item.get("url"),
            source_metadata={"category": raw_item.get("category"), "tags": raw_tags},
            is_inferred={
                "workplace_type": False,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

