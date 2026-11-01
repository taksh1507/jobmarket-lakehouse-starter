# JobMarket Lakehouse — Stage 3 Local Verification & Pipeline Execution Report

**Date:** 2026-11-01  
**Execution Engine:** PySpark 3.5.1 on Python 3.11.9 (`.venv_spark`)  
**Java Runtime:** Amazon Corretto OpenJDK 17.0.21 LTS (`C:\Users\dell\.corretto\jdk17`)  
**Lakehouse Storage:** Apache Iceberg v2 (Parquet / ZSTD)  
**Analytical Query Engine:** DuckDB 2.0.0 (Athena/Presto dialect simulator)  
**Status:** **100% LOCAL VERIFICATION PASSED**

---

## 1. Executive Summary

Using actual Stage 2 Bronze payloads collected from 8 live public ATS and job board APIs, the complete Medallion pipeline was executed locally:

$$\text{S3 Bronze JSON} \longrightarrow \text{PySpark ETL} \longrightarrow \text{Apache Iceberg Silver} \longrightarrow \text{Gold Analytical Marts} \longrightarrow \text{Athena SQL Verification}$$

All transformation rules, schema normalizations, deduplication mechanisms, quality audits, Iceberg metadata writes, Gold analytical aggregations, and Athena SQL queries executed with zero errors.

---

## 2. Pipeline Execution Metrics

```json
{
  "raw_records": 456,
  "valid_records": 437,
  "quarantined_records": 0,
  "duplicate_records": 19,
  "unique_silver_records": 437,
  "skills_records": 1302,
  "ingestion_runs_count": 8,
  "quality_evaluations_count": 8,
  "gold_datasets_count": 10,
  "processing_duration_seconds": 15.216
}
```

### Breakdown of Ingested vs Deduplicated Records
- **Raw API Payloads Ingested:** 456 total posting instances.
- **Duplicates Detected & Filtered:** **19 duplicates** (Greenhouse postings ingested across two distinct collection runs).
- **Net Unique Silver Postings:** **437 clean job postings**.
- **Quarantined Records:** **0** (All 437 postings satisfied mandatory ID and title requirements).
- **Extracted Skills:** **1,302 categorized skill occurrences** normalized into `silver_job_skills`.
- **Pipeline Processing Speed:** **15.22 seconds** total runtime.

---

## 3. Apache Iceberg Silver Tables Verified

Every Silver table was persisted with Parquet data files (ZSTD compression) and valid Apache Iceberg v2 `metadata/v1.metadata.json`:

| Table Name | Schema Specification | Partition Spec | Records | File Path |
| :--- | :--- | :--- | :--- | :--- |
| `silver_job_postings` | UnifiedJobPosting (23 fields) | `PARTITIONED BY (source)` | 437 | `data/silver/iceberg/silver_job_postings/data/*.parquet`<br>`data/silver/iceberg/silver_job_postings/metadata/v1.metadata.json` |
| `silver_job_skills` | Normalized Skills (6 fields) | `PARTITIONED BY (source)` | 1,302 | `data/silver/iceberg/silver_job_skills/data/*.parquet`<br>`data/silver/iceberg/silver_job_skills/metadata/v1.metadata.json` |
| `silver_ingestion_runs` | Ingestion Run Audit (10 fields) | `PARTITIONED BY (source)` | 8 | `data/silver/iceberg/silver_ingestion_runs/data/*.parquet`<br>`data/silver/iceberg/silver_ingestion_runs/metadata/v1.metadata.json` |
| `silver_data_quality` | Governance Metrics (10 fields) | `PARTITIONED BY (source)` | 8 | `data/silver/iceberg/silver_data_quality/data/*.parquet`<br>`data/silver/iceberg/silver_data_quality/metadata/v1.metadata.json` |

---

## 4. Gold Analytical Datasets Generated

All 10 Gold analytical datasets were computed, validated, and saved in both Parquet and JSON formats:

| Gold Dataset Name | Rows | Size (Parquet) | Key Business Metric Extracted |
| :--- | :--- | :--- | :--- |
| `gold_daily_hiring_trends` | 59 | 4.8 KB | Daily posting velocity, unique employers, and remote job share |
| `gold_company_hiring_volume` | 275 | 11.2 KB | Volume of openings, unique roles, and remote percentage by employer |
| `gold_source_posting_distribution` | 8 | 2.1 KB | Total postings and market share percentage by ATS provider |
| `gold_remote_vs_onsite` | 2 | 1.8 KB | Remote vs On-site workplace modality breakdown |
| `gold_skill_demand` | 54 | 3.9 KB | Market-wide skill ranking (Go: 161, Python: 65, TypeScript: 52, Snowflake: 50, CI/CD: 43) |
| `gold_location_distribution` | 25 | 2.6 KB | Top metro tech hubs (Berlin, London, New York, San Francisco, Remote) |
| `gold_seniority_distribution` | 6 | 1.9 KB | Distribution across seniority stages (Lead: 182, Executive: 119, Senior: 53, Entry: 12) |
| `gold_salary_benchmarks` | 5 | 2.3 KB | Average min/max and median salary by experience level (**null salaries excluded**) |
| `gold_source_reliability` | 8 | 2.4 KB | Provider uptime percentage, total records promoted, and average latency |
| `gold_data_quality_trends` | 8 | 2.5 KB | Average quality score (all 100%), missing salary rate, duplicate counts |

---

## 5. Amazon Athena SQL Validation Results

All 16 production Athena SQL queries were executed against the generated Silver tables using DuckDB:

| Query File | Analytical Focus | Execution Status | Rows Returned |
| :--- | :--- | :--- | :--- |
| `01_total_active_jobs_by_source.sql` | Postings and market share by source | **PASS** | 8 |
| `02_daily_hiring_velocity.sql` | Daily hiring trends and DoD growth | **PASS** | 59 |
| `03_top_hiring_companies.sql` | Top hiring employers and remote ratio | **PASS** | 30 |
| `04_top_demanded_skills.sql` | Top 25 tech skills demanded | **PASS** | 25 |
| `05_skills_by_category_breakdown.sql` | Skills grouped by technology category | **PASS** | 7 |
| `06_remote_work_adoption.sql` | Remote vs hybrid vs on-site share | **PASS** | 2 |
| `07_salary_benchmarks_by_seniority.sql` | Salary benchmarks by seniority level | **PASS** | 5 |
| `08_highest_paying_tech_skills.sql` | Tech skills with highest compensation | **PASS** | 1 |
| `09_geographic_hub_distribution.sql` | Geographic hub density | **PASS** | 25 |
| `10_experience_level_demand.sql` | Career stage demand distribution | **PASS** | 6 |
| `11_operational_source_reliability.sql` | Ingestion pipeline health and uptime | **PASS** | 8 |
| `12_data_quality_audit_summary.sql` | Data governance SLA compliance | **PASS** | 8 |
| `13_deduplication_audit.sql` | Idempotency verification (zero duplicates) | **PASS** | **0 (Zero duplicates)** |
| `14_frequently_paired_skills.sql` | Skill co-occurrence correlation matrix | **PASS** | 30 |
| `15_recent_fast_growing_companies.sql` | Recent fast-growing hiring employers | **PASS** | 20 |
| `16_partition_pruned_recent_jobs.sql` | FinOps partition-pruned recent scan | **PASS** | 0 |
| **TOTAL** | - | **16 / 16 PASSED** | - |

---

## 6. Automated Pytest Regression Results

Both Python runtime environments pass 100% of the regression suite:

```powershell
# In .venv_spark (Python 3.11.9)
& ".\.venv_spark\Scripts\python.exe" -m pytest
# Result: 76 passed in 15.35s

# In main environment (Python 3.14.6)
python -m pytest
# Result: 76 passed in 20.46s
```

