"""Personio XML & API adapter."""
import xml.etree.ElementTree as ET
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


class PersonioAdapter(BaseAdapter):
    """Adapter for Personio XML Career Feed."""

    def __init__(self):
        super().__init__(PROVIDER_CATALOG["personio"])

    def parse_jobs(self, raw_data: Any) -> List[Dict[str, Any]]:
        xml_text = None
        if isinstance(raw_data, dict):
            xml_text = raw_data.get("xml_content")
        elif isinstance(raw_data, str):
            xml_text = raw_data

        if not xml_text:
            return []

        jobs = []
        try:
            root = ET.fromstring(xml_text)
            for pos in root.findall(".//position"):
                job_dict = {}
                for child in pos:
                    if child.tag == "jobDescriptions":
                        texts = [desc.findtext("value") or "" for desc in child.findall("jobDescription")]
                        job_dict["description"] = "\n".join(texts)
                    else:
                        job_dict[child.tag] = child.text
                jobs.append(job_dict)
        except Exception:
            return []
        return jobs

    def normalize_job(self, raw_item: Dict[str, Any], company_name: Optional[str] = None) -> UnifiedJobPosting:
        job_id = str(raw_item.get("id", ""))
        title = raw_item.get("name", "").strip() or "Untitled Position"
        description = clean_html_text(raw_item.get("description"))

        office = raw_item.get("office")
        raw_emp = raw_item.get("employmentType")

        workplace, is_wp_inferred = normalize_workplace_type(office)
        emp_type, is_emp_inferred = normalize_employment_type(raw_emp)
        exp_level, is_exp_inferred = infer_experience_level(title, description)

        skills = extract_skills(f"{title} {description or ''}")
        posted_at = parse_iso_datetime(raw_item.get("createdAt"))

        return UnifiedJobPosting(
            source=self.name,
            source_job_id=job_id,
            company_name=company_name or "Personio Employer",
            job_title=title,
            job_description=description,
            location=office,
            employment_type=emp_type,
            workplace_type=workplace,
            required_skills=skills,
            experience_level=exp_level,
            posted_at=posted_at,
            job_url=None,
            source_metadata={"department": raw_item.get("department"), "subcompany": raw_item.get("subcompany")},
            is_inferred={
                "workplace_type": is_wp_inferred,
                "employment_type": is_emp_inferred,
                "experience_level": is_exp_inferred,
            }
        )

