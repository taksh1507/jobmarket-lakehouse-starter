"""
Bronze-to-Silver transformation pipeline for JobMarket Lakehouse.
Extracts, validates, cleans, deduplicates, and structures job postings from Bronze raw payloads.
"""
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

from jobmarket.adapters.personio import PersonioAdapter
from jobmarket.config.settings import settings
from jobmarket.normalization.currency import parse_currency
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    parse_iso_datetime,
)
from jobmarket.normalization.salary import normalize_salary
from jobmarket.normalization.skills import canonical_skill, extract_skill_mentions

logger = logging.getLogger(__name__)

# Skill category taxonomy for silver_job_skills table
SKILL_CATEGORIES = {
    # Cloud & Infra
    "AWS": "Cloud & Infrastructure",
    "GCP": "Cloud & Infrastructure",
    "Azure": "Cloud & Infrastructure",
    "Terraform": "Cloud & Infrastructure",
    "Docker": "Cloud & Infrastructure",
    "Kubernetes": "Cloud & Infrastructure",
    "Linux": "Cloud & Infrastructure",
    "CI/CD": "Cloud & Infrastructure",
    "GitHub Actions": "Cloud & Infrastructure",
    "GitLab": "Cloud & Infrastructure",
    "Ansible": "Cloud & Infrastructure",
    "CloudFormation": "Cloud & Infrastructure",
    # Big Data & Lakehouse
    "Apache Spark": "Big Data & Lakehouse",
    "PySpark": "Big Data & Lakehouse",
    "Apache Iceberg": "Big Data & Lakehouse",
    "Delta Lake": "Big Data & Lakehouse",
    "Apache Kafka": "Big Data & Lakehouse",
    "Kafka": "Big Data & Lakehouse",
    "Airflow": "Big Data & Lakehouse",
    "dbt": "Big Data & Lakehouse",
    "Snowflake": "Big Data & Lakehouse",
    "Databricks": "Big Data & Lakehouse",
    "Amazon Athena": "Big Data & Lakehouse",
    "Athena": "Big Data & Lakehouse",
    "Redshift": "Big Data & Lakehouse",
    "Amazon Redshift": "Big Data & Lakehouse",
    "BigQuery": "Big Data & Lakehouse",
    "Glue": "Big Data & Lakehouse",
    "AWS Glue": "Big Data & Lakehouse",
    "Hadoop": "Big Data & Lakehouse",
    "Hive": "Big Data & Lakehouse",
    "EMR": "Big Data & Lakehouse",
    "AWS EMR": "Big Data & Lakehouse",
    "Apache Flink": "Big Data & Lakehouse",
    # Databases
    "PostgreSQL": "Databases & Storage",
    "MySQL": "Databases & Storage",
    "MongoDB": "Databases & Storage",
    "Redis": "Databases & Storage",
    "Cassandra": "Databases & Storage",
    "DynamoDB": "Databases & Storage",
    "Elasticsearch": "Databases & Storage",
    "SQL Server": "Databases & Storage",
    "Oracle": "Databases & Storage",
    "S3": "Databases & Storage",
    "Amazon S3": "Databases & Storage",
    # Programming Languages
    "Python": "Programming Languages",
    "SQL": "Programming Languages",
    "Scala": "Programming Languages",
    "Java": "Programming Languages",
    "Go": "Programming Languages",
    "R": "Programming Languages",
    "C": "Programming Languages",
    "React": "Frameworks",
    "Spring": "Frameworks",
    "Golang": "Programming Languages",
    "Rust": "Programming Languages",
    "C++": "Programming Languages",
    "TypeScript": "Programming Languages",
    "JavaScript": "Programming Languages",
    "Bash": "Programming Languages",
    "Shell": "Programming Languages",
    # Analytics & ML
    "Pandas": "Analytics & Machine Learning",
    "NumPy": "Analytics & Machine Learning",
    "Scikit-Learn": "Analytics & Machine Learning",
    "PyTorch": "Analytics & Machine Learning",
    "TensorFlow": "Analytics & Machine Learning",
    "MLflow": "Analytics & Machine Learning",
    "Tableau": "Analytics & Machine Learning",
    "Power BI": "Analytics & Machine Learning",
    "Looker": "Analytics & Machine Learning",
    # Practices
    "Data Modeling": "Data Engineering Practices",
    "ETL": "Data Engineering Practices",
    "ELT": "Data Engineering Practices",
    "Data Lakehouse": "Data Engineering Practices",
    "Data Governance": "Data Engineering Practices",
    "Data Warehousing": "Data Engineering Practices",
    "Data Pipeline": "Data Engineering Practices",
}


def classify_skill_category(skill_name: str) -> str:
    """Return categorized skill domain."""
    return SKILL_CATEGORIES.get(skill_name, "General Technical")


def compute_content_hash(
    title: str,
    company: str,
    description: Optional[str],
    location: Optional[str],
    salary_min: Optional[float],
    salary_max: Optional[float],
    skills: List[str]
) -> str:
    """Generate SHA-256 content hash representing record state."""
    raw = (
        f"{title.strip().lower()}|{company.strip().lower()}|"
        f"{(description or '').strip()[:200]}|{(location or '').strip().lower()}|"
        f"{salary_min or ''}|{salary_max or ''}|{','.join(sorted(skills))}"
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def company_from_board_url(url: Any, hosts: Tuple[str, ...]) -> Optional[str]:
    """Return the board slug from a hosted job URL such as https://<host>/<slug>/<job id>."""
    parsed = urlparse(str(url or ""))
    if parsed.hostname not in hosts:
        return None
    return unquote(parsed.path.strip("/").split("/")[0]) or None


def extract_raw_jobs_from_payload(payload_data: Any, source: str) -> List[Dict[str, Any]]:
    """Extract individual job dictionaries based on provider API structure."""
    if not payload_data:
        return []

    # Personio serves XML, stored either as text or wrapped as {"xml_content": ...}
    if source == "personio" and (
        isinstance(payload_data, str)
        or (isinstance(payload_data, dict) and "xml_content" in payload_data)
    ):
        return PersonioAdapter().parse_jobs(payload_data)

    if isinstance(payload_data, list):
        return [item for item in payload_data if isinstance(item, dict)]

    if isinstance(payload_data, dict):
        if source == "greenhouse" and "jobs" in payload_data:
            return payload_data.get("jobs", [])
        elif source == "lever" and ("postings" in payload_data or isinstance(payload_data, list)):
            return payload_data if isinstance(payload_data, list) else payload_data.get("postings", [])
        elif source == "ashby" and "jobs" in payload_data:
            return payload_data.get("jobs", [])
        elif source == "smartrecruiters" and "content" in payload_data:
            return payload_data.get("content", [])
        elif source == "breezy" and isinstance(payload_data, list):
            return payload_data
        elif source == "himalayas" and "jobs" in payload_data:
            return payload_data.get("jobs", [])
        elif source == "remotive" and "jobs" in payload_data:
            return payload_data.get("jobs", [])
        elif source == "arbeitnow" and "data" in payload_data:
            return payload_data.get("data", [])
        elif "jobs" in payload_data:
            return payload_data["jobs"]
        elif "data" in payload_data:
            return payload_data["data"]
        # Fallback: if the dictionary represents an individual raw job record
        elif any(k in payload_data for k in ["title", "slug", "name", "text", "job_title", "id"]):
            return [payload_data]

    return []


def transform_single_raw_job(
    raw_item: Dict[str, Any],
    source: str,
    run_id: str,
    collected_at: Optional[datetime] = None
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Transform and validate one raw job item into Silver normalized format.
    Returns (normalized_dict, None) or (None, quarantine_dict).
    """
    if not isinstance(raw_item, dict):
        return None, {"source": source, "run_id": run_id, "error": "Item is not a dictionary", "raw": str(raw_item)}

    ts_collected = collected_at or datetime.now(timezone.utc)
    if ts_collected.tzinfo is None:
        ts_collected = ts_collected.replace(tzinfo=timezone.utc)

    # 1. Source-specific field extraction
    source_job_id = None
    title = None
    company = None
    description = None
    location = None
    country = None
    employment_type_raw = None
    workplace_type = "UNSPECIFIED"
    posting_status = "RECENTLY_OBSERVED"
    s_min = None
    s_max = None
    s_curr = None
    s_period = None
    raw_skills = []
    seniority_raw = None
    posted_raw = None
    updated_raw = None
    job_url = None
    app_url = None

    try:
        if source == "greenhouse":
            source_job_id = str(raw_item.get("id", ""))
            title = raw_item.get("title", "")
            company = raw_item.get("company_name") or "Greenhouse Employer"
            description = clean_html_text(raw_item.get("content"))
            loc_dict = raw_item.get("location")
            location = loc_dict.get("name") if isinstance(loc_dict, dict) else str(loc_dict or "")
            job_url = raw_item.get("absolute_url")
            app_url = job_url
            updated_raw = raw_item.get("updated_at")
            if raw_item.get("status"):
                posting_status = "ACTIVE" if str(raw_item.get("status")).lower() == "active" else "CLOSED"

        elif source == "lever":
            source_job_id = str(raw_item.get("id", ""))
            title = raw_item.get("text", "")
            company = (
                raw_item.get("company_name")
                or company_from_board_url(raw_item.get("hostedUrl"), ("jobs.lever.co", "jobs.eu.lever.co"))
                or "Lever Employer"
            )
            description = clean_html_text(raw_item.get("descriptionPlain") or raw_item.get("description"))
            cats = raw_item.get("categories") or {}
            location = cats.get("location") or "Remote"
            workplace_type = "REMOTE" if cats.get("workplaceType") == "remote" else "UNSPECIFIED"
            employment_type_raw = cats.get("commitment")
            sal_range = raw_item.get("salaryRange") or {}
            if isinstance(sal_range, dict) and sal_range:
                s_min = sal_range.get("min")
                s_max = sal_range.get("max")
                s_curr = sal_range.get("currency")
                s_period = sal_range.get("interval")
            job_url = raw_item.get("hostedUrl")
            app_url = raw_item.get("applyUrl")
            posted_raw = raw_item.get("createdAt")
            if raw_item.get("state"):
                posting_status = "ACTIVE" if str(raw_item.get("state")).lower() == "active" else "CLOSED"

        elif source == "ashby":
            source_job_id = str(raw_item.get("id", ""))
            title = raw_item.get("title", "")
            company = (
                raw_item.get("company_name")
                or company_from_board_url(raw_item.get("jobUrl"), ("jobs.ashbyhq.com",))
                or "Ashby Employer"
            )
            description = clean_html_text(raw_item.get("descriptionHtml") or raw_item.get("descriptionPlain"))
            location = raw_item.get("location") or "Remote"
            employment_type_raw = raw_item.get("employmentType")
            if raw_item.get("isRemote"):
                workplace_type = "REMOTE"
            comp = raw_item.get("compensation") or {}
            tier = (comp.get("compensationTiers") or [{}])[0] if isinstance(comp.get("compensationTiers"), list) else {}
            s_min = tier.get("min")
            s_max = tier.get("max")
            s_curr = comp.get("currency")
            s_period = comp.get("compensationPeriod")
            posted_raw = raw_item.get("publishedAt")
            job_url = raw_item.get("jobUrl")
            app_url = raw_item.get("applyUrl")
            if raw_item.get("status"):
                posting_status = "ACTIVE" if str(raw_item.get("status")).lower() == "active" else "CLOSED"

        elif source == "smartrecruiters":
            source_job_id = str(raw_item.get("id", ""))
            title = raw_item.get("name", "")
            company = (raw_item.get("company") or {}).get("name") or "SmartRecruiters Employer"
            loc = raw_item.get("location") or {}
            location = f"{loc.get('city', '')}, {loc.get('region', '')}".strip(", ")
            country = loc.get("country")
            employment_type_raw = (raw_item.get("typeOfEmployment") or {}).get("label")
            posted_raw = raw_item.get("releasedDate")
            job_url = raw_item.get("ref")

        elif source == "breezy":
            source_job_id = str(raw_item.get("id") or raw_item.get("_id") or "")
            title = raw_item.get("name", "")
            company = raw_item.get("company_name") or "Breezy Employer"
            loc = raw_item.get("location") or {}
            location = loc.get("name") if isinstance(loc, dict) else str(loc)
            if (raw_item.get("type") or {}).get("is_remote"):
                workplace_type = "REMOTE"
            job_url = raw_item.get("url")
            app_url = raw_item.get("url")

        elif source == "himalayas":
            source_job_id = str(raw_item.get("guid") or raw_item.get("id") or raw_item.get("slug") or "")
            title = raw_item.get("title", "")
            company = raw_item.get("companyName") or "Himalayas Employer"
            description = clean_html_text(raw_item.get("description"))
            location = raw_item.get("location") or "Remote"
            workplace_type = "REMOTE"
            employment_type_raw = raw_item.get("employmentType")
            seniority_raw = raw_item.get("seniority")
            s_min = raw_item.get("minSalary")
            s_max = raw_item.get("maxSalary")
            s_curr = raw_item.get("currency")
            s_period = raw_item.get("salaryPeriod")
            raw_skills = raw_item.get("skills") or []
            posted_raw = raw_item.get("pubDate") or raw_item.get("createdAt")
            app_url = raw_item.get("applicationLink") or raw_item.get("applicationUrl") or raw_item.get("guid")
            job_url = app_url

        elif source == "remotive":
            source_job_id = str(raw_item.get("id", ""))
            title = raw_item.get("title", "")
            company = raw_item.get("company_name") or "Remotive Employer"
            description = clean_html_text(raw_item.get("description"))
            location = raw_item.get("candidate_required_location") or "Remote"
            workplace_type = "REMOTE"
            employment_type_raw = raw_item.get("job_type")
            salary_str = raw_item.get("salary")
            if salary_str:
                from jobmarket.normalization.currency import parse_salary_range
                s_min_r, s_max_r, s_curr_r = parse_salary_range(str(salary_str))
                s_min = s_min_r
                s_max = s_max_r
                s_curr = s_curr_r or ("USD" if "$" in str(salary_str) else None)
                sal_low = str(salary_str).lower()
                if "/month" in sal_low or "month" in sal_low:
                    s_period = "monthly"
                elif "/year" in sal_low or "year" in sal_low or "annual" in sal_low:
                    s_period = "annual"
                elif "/hour" in sal_low or "/hr" in sal_low or "hourly" in sal_low:
                    s_period = "hourly"
            raw_skills = raw_item.get("tags") or []
            posted_raw = raw_item.get("publication_date")
            job_url = raw_item.get("url")
            app_url = job_url

        elif source == "arbeitnow":
            source_job_id = str(raw_item.get("slug") or raw_item.get("id") or "")
            title = raw_item.get("title", "")
            company = raw_item.get("company_name") or "Arbeitnow Employer"
            description = clean_html_text(raw_item.get("description"))
            location = raw_item.get("location") or "Remote"
            if raw_item.get("remote"):
                workplace_type = "REMOTE"
            raw_skills = raw_item.get("tags") or []
            job_type_list = raw_item.get("job_types") or []
            if job_type_list and isinstance(job_type_list, list):
                employment_type_raw = job_type_list[0]
            posted_raw = raw_item.get("created_at")
            job_url = raw_item.get("url")
            app_url = job_url

        elif source == "personio":
            source_job_id = str(raw_item.get("id") or "")
            title = raw_item.get("name") or ""
            company = raw_item.get("subcompany") or settings.personio_company or "Personio Employer"
            description = clean_html_text(raw_item.get("description"))
            location = raw_item.get("office")
            employment_type_raw = raw_item.get("employmentType")
            seniority_raw = raw_item.get("seniority")
            posted_raw = raw_item.get("createdAt")

        # Fallback extraction
        if not source_job_id:
            source_job_id = str(raw_item.get("id") or raw_item.get("job_id") or raw_item.get("guid") or "")
        if not title:
            title = str(raw_item.get("title") or raw_item.get("name") or raw_item.get("position") or "")
        if not company:
            company = str(raw_item.get("company") or raw_item.get("company_name") or f"{source} Employer")
        if s_min is None:
            s_min = raw_item.get("salary_min") or raw_item.get("salary_from") or raw_item.get("min_salary")
        if s_max is None:
            s_max = raw_item.get("salary_max") or raw_item.get("salary_to") or raw_item.get("max_salary")
        if s_curr is None:
            s_curr = raw_item.get("currency") or raw_item.get("salary_currency")

        # 2. Strict validation: Title and source_job_id cannot be blank
        source_job_id = source_job_id.strip()
        title = title.strip()
        company = company.strip()
        if not source_job_id or not title:
            return None, {
                "source": source,
                "run_id": run_id,
                "error": "Missing mandatory identifier: source_job_id or job_title is blank",
                "raw_item": raw_item
            }

        # 3. Canonical identifiers
        canonical_job_id = f"{source}:{source_job_id}"

        # 4. Normalization
        norm_emp_type, _ = normalize_employment_type(employment_type_raw)
        norm_exp_level, _ = infer_experience_level(title, seniority_raw)

        norm_curr = parse_currency(s_curr)
        sal_data = normalize_salary(
            min_val=s_min,
            max_val=s_max,
            currency=norm_curr,
            period=s_period,
            context_text=f"{title} {description or ''}"
        )

        # Skill extraction
        mentions = extract_skill_mentions(f"{title}. {description or ''}")
        # Provider tags include job categories, so keep only known skills
        tagged = {canonical_skill(tag) for tag in raw_skills} - {None}
        combined_skills = sorted(tagged | {m["skill"] for m in mentions})
        preferred_skills = sorted(m["skill"] for m in mentions if m["requirement"] == "preferred")

        content_hash = compute_content_hash(
            title=title,
            company=company,
            description=description,
            location=location,
            salary_min=sal_data["salary_min_annualized"],
            salary_max=sal_data["salary_max_annualized"],
            skills=combined_skills
        )

        posted_dt = parse_iso_datetime(posted_raw)
        updated_dt = parse_iso_datetime(updated_raw)

        ingestion_date = ts_collected.date()

        record = {
            "preferred_skills": preferred_skills,
            "canonical_job_id": canonical_job_id,
            "source": source,
            "source_job_id": source_job_id,
            "content_hash": content_hash,
            "company_name": company,
            "job_title": title,
            "job_description": description,
            "posting_status": posting_status,
            "location": location,
            "country": country,
            "employment_type": norm_emp_type,
            "workplace_type": workplace_type,
            "salary_min": sal_data["salary_min_annualized"],
            "salary_max": sal_data["salary_max_annualized"],
            "salary_min_original": sal_data["salary_min_original"],
            "salary_max_original": sal_data["salary_max_original"],
            "salary_currency": sal_data["salary_currency"],
            "salary_period": sal_data["salary_period"],
            "salary_min_annualized": sal_data["salary_min_annualized"],
            "salary_max_annualized": sal_data["salary_max_annualized"],
            "salary_normalization_status": sal_data["salary_normalization_status"],
            "required_skills": combined_skills,
            "experience_level": norm_exp_level,
            "posted_at": posted_dt,
            "updated_at": updated_dt,
            "collected_at": ts_collected,
            "job_url": job_url,
            "application_url": app_url,
            "run_id": run_id,
            "ingestion_date": ingestion_date
        }
        return record, None

    except Exception as e:
        logger.warning(f"[{source}] Failed to normalize record: {e}")
        return None, {
            "source": source,
            "run_id": run_id,
            "error": str(e),
            "raw_item": raw_item
        }


QUALITY_PASS_SCORE = 80.0


def record_quality(record: Dict[str, Any]) -> Tuple[float, List[str]]:
    """
    Score one posting on fields every role should have, technical or not.
    Skills and salary are optional, so their absence is reported, not penalised.
    Returns (score 0-100, failed check names).
    """
    company = str(record.get("company_name") or "")
    url = str(record.get("job_url") or record.get("application_url") or "")
    low, high = record.get("salary_min"), record.get("salary_max")
    posted = record.get("posted_at")
    checks = {
        "employer_identified": bool(company) and not company.endswith(" Employer"),
        "description_present": len(str(record.get("job_description") or "").strip()) >= 30,
        "location_or_workplace_known": bool(record.get("location"))
        or record.get("workplace_type") not in (None, "", "UNSPECIFIED"),
        "valid_url": url.startswith(("http://", "https://")),
        "consistent_values": not (low is not None and high is not None and low > high)
        and not (isinstance(posted, datetime) and posted.tzinfo
                 and posted > datetime.now(timezone.utc) + timedelta(days=1)),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return round(100 * (len(checks) - len(failed)) / len(checks), 2), failed


def process_bronze_dataset(
    bronze_payloads: List[Dict[str, Any]],
    source: str,
    run_id: str
) -> Dict[str, Any]:
    """
    Process an entire Bronze payload batch:
    - Extracts raw records
    - Normalizes valid records
    - Routes invalid to quarantine
    - Deduplicates records by canonical_job_id (latest timestamp wins)
    - Flattens skills into silver_job_skills records
    - Computes quality metrics
    """
    valid_records = []
    quarantined = []
    skills_records = []
    raw_total = 0

    seen_canonical: Dict[str, Dict[str, Any]] = {}
    duplicates_found = 0

    for payload in bronze_payloads:
        if isinstance(payload, dict):
            payload_content = payload.get("data", payload)
            coll_str = payload.get("collection_timestamp")
        elif isinstance(payload, list):
            payload_content = payload
            coll_str = None
        else:
            payload_content = payload
            coll_str = None

        raw_jobs = extract_raw_jobs_from_payload(payload_content, source)
        raw_total += len(raw_jobs)

        coll_dt = parse_iso_datetime(coll_str) if coll_str else datetime.now(timezone.utc)

        for item in raw_jobs:
            norm_rec, err = transform_single_raw_job(
                raw_item=item,
                source=source,
                run_id=run_id,
                collected_at=coll_dt
            )
            if err:
                quarantined.append(err)
            elif norm_rec:
                cid = norm_rec["canonical_job_id"]
                if cid in seen_canonical:
                    duplicates_found += 1
                    # Keep latest
                    existing = seen_canonical[cid]
                    if (norm_rec["collected_at"] or datetime.min) > (existing["collected_at"] or datetime.min):
                        seen_canonical[cid] = norm_rec
                else:
                    seen_canonical[cid] = norm_rec

    deduped_postings = list(seen_canonical.values())

    # Generate silver_job_skills child records
    for job in deduped_postings:
        for sk in job.get("required_skills", []):
            skills_records.append({
                "canonical_job_id": job["canonical_job_id"],
                "source": job["source"],
                "company_name": job["company_name"],
                "skill_name": sk,
                "skill_category": classify_skill_category(sk),
                "extracted_at": job["collected_at"]
            })

    # Quality metrics
    total_valid = len(deduped_postings)
    missing_salaries = sum(1 for j in deduped_postings if j["salary_min"] is None and j["salary_max"] is None)
    missing_skills = sum(1 for j in deduped_postings if not j["required_skills"])

    missing_sal_pct = round(missing_salaries / total_valid * 100, 2) if total_valid else 0.0
    missing_sk_pct = round(missing_skills / total_valid * 100, 2) if total_valid else 0.0
    # None means nothing was evaluated, which is not the same as a score of zero
    quality_score: Optional[float] = None
    failed_checks: Dict[str, int] = {}
    if total_valid or quarantined:
        results = [record_quality(job) for job in deduped_postings]
        for _, failed in results:
            for name in failed:
                failed_checks[name] = failed_checks.get(name, 0) + 1
        # Quarantined items score zero, so they pull the dataset score down
        quality_score = round(sum(score for score, _ in results) / (total_valid + len(quarantined)), 2)

    return {
        "raw_records_count": raw_total,
        "valid_records_count": total_valid,
        "quarantined_records_count": len(quarantined),
        "duplicate_count": duplicates_found,
        "deduped_postings": deduped_postings,
        "skills_records": skills_records,
        "quarantined": quarantined,
        "metrics": {
            "quality_score": quality_score,
            "missing_salary_pct": missing_sal_pct,
            "missing_skills_pct": missing_sk_pct,
            "failed_checks": failed_checks,
            "pass_threshold": quality_score is not None and quality_score >= QUALITY_PASS_SCORE
        }
    }
