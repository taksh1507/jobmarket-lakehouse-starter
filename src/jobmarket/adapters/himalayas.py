"""Himalayas Remote Jobs API adapter."""
from typing import Any, Dict, List, Optional
from jobmarket.adapters.base import BaseAdapter
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.models.job import JobPostingStatus, UnifiedJobPosting, WorkplaceType
from jobmarket.normalization.currency import parse_currency
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    parse_iso_datetime,
)
from jobmarket.normalization.salary import normalize_salary
from jobmarket.normalization.skills import extract_skills


class HimalayasAdapter(BaseAdapter):
    """Adapter for Himalayas public remote jobs API."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["himalayas"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_data, dict):
            return raw_data.get("jobs", [])
        return []

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("guid") or raw_item.get("id") or raw_item.get("slug") or "")
        title = raw_item.get("title", "").strip() or "Untitled Position"
        comp_name = raw_item.get("companyName") or company_name or "Himalayas Employer"
        description = clean_html_text(raw_item.get("description"))

        location = raw_item.get("location") or "Remote"
        emp_type, is_emp_inferred = normalize_employment_type(raw_item.get("employmentType"))
        exp_level, is_exp_inferred = infer_experience_level(title, raw_item.get("seniority"))

        # Compensation normalization
        s_min = raw_item.get("minSalary")
        s_max = raw_item.get("maxSalary")
        s_curr = parse_currency(raw_item.get("currency"))
        s_period = raw_item.get("salaryPeriod")
        sal_data = normalize_salary(
            min_val=s_min,
            max_val=s_max,
            currency=s_curr,
            period=s_period,
            context_text=description
        )

        # Skill extraction
        raw_skills = raw_item.get("skills") or []
        skills = list(set(raw_skills + extract_skills(f"{title} {description or ''}")))

        posted_at = parse_iso_datetime(raw_item.get("pubDate") or raw_item.get("createdAt"))

        app_url = raw_item.get("applicationLink") or raw_item.get("applicationUrl") or raw_item.get("guid")

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=comp_name,
            job_title=title,
            job_description=description,
            posting_status=JobPostingStatus.RECENTLY_OBSERVED.value,
            location=location,
            employment_type=emp_type,
            workplace_type=WorkplaceType.REMOTE.value,  # Himalayas is dedicated remote portal
            salary_min_original=sal_data["salary_min_original"],
            salary_max_original=sal_data["salary_max_original"],
            salary_currency=sal_data["salary_currency"],
            salary_period=sal_data["salary_period"],
            salary_min_annualized=sal_data["salary_min_annualized"],
            salary_max_annualized=sal_data["salary_max_annualized"],
            salary_normalization_status=sal_data["salary_normalization_status"],
            salary_min=sal_data["salary_min_annualized"],
            salary_max=sal_data["salary_max_annualized"],
            required_skills=sorted(skills),
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=raw_item.get("guid") or app_url,
            application_url=app_url,
            source_metadata={"himalayas_guid": raw_item.get("guid"), "categories": raw_item.get("categories")},
            is_inferred={
                "workplace_type": False,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )
