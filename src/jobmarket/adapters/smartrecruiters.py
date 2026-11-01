"""SmartRecruiters Candidate API adapter."""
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


class SmartRecruitersAdapter(BaseAdapter):
    """Adapter for SmartRecruiters public postings API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["smartrecruiters"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("content", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("name", "").strip() or "Untitled Position"

        company_info = raw_item.get("company") or {}
        comp_name = company_info.get("name") if isinstance(company_info, dict) else company_name

        location_info = raw_item.get("location") or {}
        city = location_info.get("city")
        country = location_info.get("country")
        loc_str = f"{city}, {country}" if city and country else (city or country or None)

        emp_type_info = raw_item.get("typeOfEmployment") or {}
        raw_emp = emp_type_info.get("label") if isinstance(emp_type_info, dict) else str(emp_type_info)

        workplace, is_wp_inferred = normalize_workplace_type(loc_str)
        emp_type, is_emp_inferred = normalize_employment_type(raw_emp)
        exp_level, is_exp_inferred = infer_experience_level(title)

        skills = extract_skills(title)
        posted_at = parse_iso_datetime(raw_item.get("releasedDate"))

        # Smartrecruiters posting URL
        job_url = f"https://jobs.smartrecruiters.com/{company_name or 'company'}/{job_id}"

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name or "SmartRecruiters Employer",
            job_title=title,
            job_description=None,  # Detailed description available via job detail endpoint
            location=loc_str,
            country=country,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=job_url,
            application_url=job_url,
            source_metadata={"smartrecruiters_id": raw_item.get("id"), "ref_number": raw_item.get("refNumber")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

