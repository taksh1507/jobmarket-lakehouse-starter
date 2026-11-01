"""Arbeitnow Job Board API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


class ArbeitnowAdapter(BaseAdapter):
    """Adapter for Arbeitnow European and remote job board API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["arbeitnow"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("data", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("slug") or "")
        title = raw_item.get("title", "").strip() or "Untitled Position"
        comp_name = raw_item.get("company_name") or company_name or "Arbeitnow Employer"
        description = clean_html_text(raw_item.get("description"))

        location = raw_item.get("location")
        is_remote = raw_item.get("remote", False)

        job_types = raw_item.get("job_types") or []
        raw_emp = job_types[0] if job_types else None

        workplace, is_wp_inferred = normalize_workplace_type(location, is_remote=is_remote)
        emp_type, is_emp_inferred = normalize_employment_type(raw_emp)
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        tags = raw_item.get("tags") or []
        skills = list(set(tags + extract_skills(f"{title} {description or ''}")))

        posted_at = parse_iso_datetime(raw_item.get("created_at"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name,
            job_title=title,
            job_description=description,
            location=location,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=sorted(skills),
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("url"),
            application_url=raw_item.get("url"),
            source_metadata={"tags": tags, "job_types": job_types},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

