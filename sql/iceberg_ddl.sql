-- ==============================================================================
-- JobMarket Lakehouse — Apache Iceberg DDL (AWS Athena / Glue Catalog)
-- ==============================================================================

-- Create Catalog Database
CREATE DATABASE IF NOT EXISTS jobmarket_lakehouse
LOCATION 's3://jobmarket-bronze-lakehouse/metadata/';

-- ==============================================================================
-- 1. SILVER LAYER: Standardized, Deduplicated Clean Postings Table (Apache Iceberg)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS jobmarket_lakehouse.silver_job_postings (
    source STRING COMMENT 'Recruitment API source name',
    source_job_id STRING COMMENT 'Unique identifier in source system',
    company_name STRING COMMENT 'Employer company name',
    job_title STRING COMMENT 'Cleaned job position title',
    job_description STRING COMMENT 'HTML-stripped full job description',
    location STRING COMMENT 'Normalized location string',
    country STRING COMMENT 'ISO country code or country name',
    employment_type STRING COMMENT 'FULL_TIME, PART_TIME, CONTRACT, INTERNSHIP',
    workplace_type STRING COMMENT 'REMOTE, HYBRID, ON_SITE, UNSPECIFIED',
    salary_min DOUBLE COMMENT 'Minimum annual salary',
    salary_max DOUBLE COMMENT 'Maximum annual salary',
    salary_currency STRING COMMENT 'ISO 4217 3-letter currency code',
    required_skills ARRAY<STRING> COMMENT 'Extracted technical competencies',
    experience_level STRING COMMENT 'ENTRY, MID, SENIOR, LEAD, EXECUTIVE',
    posted_at TIMESTAMP COMMENT 'Original posting timestamp (UTC)',
    updated_at TIMESTAMP COMMENT 'Last updated timestamp (UTC)',
    collected_at TIMESTAMP COMMENT 'Platform ingestion timestamp (UTC)',
    job_url STRING COMMENT 'Posting URL',
    application_url STRING COMMENT 'Application URL',
    is_inferred MAP<STRING, BOOLEAN> COMMENT 'Tracks derived/inferred attributes',
    ingestion_date DATE COMMENT 'Partition key: UTC ingestion date'
)
PARTITIONED BY (ingestion_date, source)
LOCATION 's3://jobmarket-silver-lakehouse/silver_job_postings/'
TBLPROPERTIES (
    'table_type'='ICEBERG',
    'format'='parquet',
    'write_compression'='zstd',
    'history.expire.max-snapshot-age-ms'='604800000', -- 7 days retention
    'optimize_compaction_min_file_size_bytes'='10485760' -- 10MB compaction
);

-- ==============================================================================
-- 2. GOLD LAYER: Skill Demand Analytics (Apache Iceberg)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS jobmarket_lakehouse.gold_skill_demand (
    skill STRING COMMENT 'Technical skill name',
    job_count BIGINT COMMENT 'Number of postings mentioning skill',
    avg_salary_usd DOUBLE COMMENT 'Average midpoint salary in USD for postings with skill',
    remote_posting_count BIGINT COMMENT 'Number of remote postings demanding this skill',
    top_company_sample ARRAY<STRING> COMMENT 'Companies hiring most actively for this skill',
    report_date DATE COMMENT 'Aggregation snapshot date'
)
PARTITIONED BY (report_date)
LOCATION 's3://jobmarket-gold-lakehouse/gold_skill_demand/'
TBLPROPERTIES (
    'table_type'='ICEBERG',
    'format'='parquet',
    'write_compression'='zstd'
);

-- ==============================================================================
-- 3. GOLD LAYER: Hiring Trends and Salary Distribution (Apache Iceberg)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS jobmarket_lakehouse.gold_hiring_trends (
    posting_date DATE COMMENT 'Date posted (UTC)',
    company_name STRING COMMENT 'Employer name',
    role_category STRING COMMENT 'Normalized domain/role',
    workplace_type STRING COMMENT 'Workplace modality',
    total_openings BIGINT COMMENT 'Count of open postings',
    median_salary_usd DOUBLE COMMENT 'Median salary estimate',
    report_date DATE COMMENT 'Snapshot date'
)
PARTITIONED BY (report_date)
LOCATION 's3://jobmarket-gold-lakehouse/gold_hiring_trends/'
TBLPROPERTIES (
    'table_type'='ICEBERG',
    'format'='parquet',
    'write_compression'='zstd'
);

-- ==============================================================================
-- 4. GOLD LAYER: Data Source Reliability & Ingestion Health
-- ==============================================================================
CREATE TABLE IF NOT EXISTS jobmarket_lakehouse.gold_source_reliability (
    source STRING COMMENT 'Provider source name',
    run_date DATE COMMENT 'Run execution date',
    status STRING COMMENT 'Verification / ingestion status',
    http_status INT COMMENT 'HTTP response code',
    jobs_collected BIGINT COMMENT 'Total jobs parsed',
    quality_score DOUBLE COMMENT 'Data quality score (0 - 100%)',
    dq_failure_count BIGINT COMMENT 'Count of records failing DQ rules'
)
PARTITIONED BY (run_date)
LOCATION 's3://jobmarket-gold-lakehouse/gold_source_reliability/'
TBLPROPERTIES (
    'table_type'='ICEBERG',
    'format'='parquet',
    'write_compression'='zstd'
);

