"""Stage 3 Data Audit: Inspect Bronze and Silver payloads for schema consistency, missing values, duplicates, and date formats."""
import boto3
import json
from collections import Counter, defaultdict
from datetime import datetime

def audit_s3_data():
    session = boto3.Session(profile_name='jobmarket', region_name='us-east-1')
    s3 = session.client('s3')
    bucket = 'jobmarket-lakehouse-dev-3ef1081d'

    # List silver files
    resp = s3.list_objects_v2(Bucket=bucket, Prefix='silver/')
    silver_keys = [o['Key'] for o in resp.get('Contents', []) if o['Key'].endswith('.json') and not o['Key'].endswith('/')]

    sources_audited = set()
    total_records = 0
    records_by_source = Counter()
    missing_counts = defaultdict(int)
    field_types = defaultdict(set)
    duplicate_source_ids = defaultdict(list)
    duplicate_titles_company = defaultdict(list)
    date_formats_found = defaultdict(int)
    currency_counts = Counter()
    salary_count = 0
    remote_types = Counter()
    experience_levels = Counter()
    skills_distribution = Counter()

    all_jobs = []

    for key in silver_keys:
        obj = s3.get_object(Bucket=bucket, Key=key)
        data = json.loads(obj['Body'].read().decode('utf-8'))
        if not isinstance(data, list):
            continue

        for item in data:
            total_records += 1
            src = item.get('source', 'unknown')
            sources_audited.add(src)
            records_by_source[src] += 1
            all_jobs.append(item)

            # Check missing fields
            for field in [
                'source', 'source_job_id', 'company_name', 'job_title', 'job_description',
                'location', 'country', 'employment_type', 'workplace_type',
                'salary_min', 'salary_max', 'salary_currency', 'required_skills',
                'experience_level', 'posted_at', 'collected_at', 'job_url', 'application_url'
            ]:
                val = item.get(field)
                if val is None or val == "" or val == []:
                    missing_counts[field] += 1
                if val is not None:
                    field_types[field].add(type(val).__name__)

            # Deduplication checks
            s_id = item.get('source_job_id')
            if s_id:
                duplicate_source_ids[f"{src}:{s_id}"].append(item)

            title_comp = f"{src}|{item.get('company_name', '')}|{item.get('job_title', '')}"
            duplicate_titles_company[title_comp].append(item)

            # Date format checks
            posted = item.get('posted_at')
            if posted:
                try:
                    dt = datetime.fromisoformat(posted.replace("Z", "+00:00"))
                    date_formats_found["ISO 8601 UTC"] += 1
                except Exception as e:
                    date_formats_found[f"Invalid: {type(e).__name__}"] += 1

            # Salary checks
            s_min = item.get('salary_min')
            s_max = item.get('salary_max')
            curr = item.get('salary_currency')
            if s_min is not None or s_max is not None:
                salary_count += 1
                if curr:
                    currency_counts[curr] += 1
                else:
                    currency_counts['None'] += 1

            # Categorical checks
            remote_types[str(item.get('workplace_type'))] += 1
            experience_levels[str(item.get('experience_level'))] += 1

            for sk in item.get('required_skills', []):
                skills_distribution[sk] += 1

    # Duplicates calculation
    exact_id_duplicates = {k: v for k, v in duplicate_source_ids.items() if len(v) > 1}
    title_comp_duplicates = {k: v for k, v in duplicate_titles_company.items() if len(v) > 1}

    report = {
        "total_records": total_records,
        "sources_count": len(sources_audited),
        "records_by_source": dict(records_by_source),
        "missing_counts": dict(missing_counts),
        "missing_percentages": {k: round(v / total_records * 100, 2) for k, v in missing_counts.items()},
        "salary_records_count": salary_count,
        "salary_coverage_pct": round(salary_count / total_records * 100, 2) if total_records else 0,
        "currency_distribution": dict(currency_counts),
        "workplace_types": dict(remote_types),
        "experience_levels": dict(experience_levels),
        "top_skills": skills_distribution.most_common(15),
        "exact_id_duplicates_count": len(exact_id_duplicates),
        "exact_id_duplicates_keys": list(exact_id_duplicates.keys())[:10],
        "date_formats": dict(date_formats_found)
    }

    print(json.dumps(report, indent=2))
    return report

if __name__ == '__main__':
    audit_s3_data()

