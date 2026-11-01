-- ==============================================================================
-- JobMarket Lakehouse — Advanced Athena SQL Analytics (Gold Layer Queries)
-- ==============================================================================

-- 1. Skill Demand Ranking & Market Prevalence
-- Analyzes which technologies are most requested in job postings
SELECT
    skill,
    COUNT(DISTINCT source_job_id) AS total_postings,
    ROUND(COUNT(DISTINCT source_job_id) * 100.0 / (SELECT COUNT(*) FROM jobmarket_lakehouse.silver_job_postings), 2) AS demand_percentage,
    ROUND(AVG((salary_min + salary_max) / 2.0), 0) AS avg_midpoint_salary_usd
FROM jobmarket_lakehouse.silver_job_postings
CROSS JOIN UNNEST(required_skills) AS t(skill)
WHERE salary_currency = 'USD' OR salary_currency IS NULL
GROUP BY skill
ORDER BY total_postings DESC
LIMIT 25;

-- 2. Remote vs. On-Site Ratio by Seniority Level
SELECT
    COALESCE(experience_level, 'UNSPECIFIED') AS seniority_level,
    COUNT(*) AS total_positions,
    SUM(CASE WHEN workplace_type = 'REMOTE' THEN 1 ELSE 0 END) AS remote_count,
    SUM(CASE WHEN workplace_type = 'HYBRID' THEN 1 ELSE 0 END) AS hybrid_count,
    SUM(CASE WHEN workplace_type = 'ON_SITE' THEN 1 ELSE 0 END) AS onsite_count,
    ROUND(SUM(CASE WHEN workplace_type = 'REMOTE' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS remote_percentage
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY experience_level
ORDER BY total_positions DESC;

-- 3. Top Hiring Companies and Compensation Ranges
SELECT
    company_name,
    COUNT(*) AS active_openings,
    COUNT(DISTINCT workplace_type) AS workplace_modalities,
    ROUND(MIN(salary_min), 0) AS min_starting_salary,
    ROUND(MAX(salary_max), 0) AS max_offered_salary,
    ROUND(AVG((salary_min + salary_max) / 2.0), 0) AS avg_compensation_usd
FROM jobmarket_lakehouse.silver_job_postings
WHERE salary_currency = 'USD' AND salary_min IS NOT NULL
GROUP BY company_name
HAVING COUNT(*) >= 2
ORDER BY active_openings DESC, avg_compensation_usd DESC
LIMIT 20;

-- 4. Ingestion Reliability & Provider Data Quality Summary
SELECT
    source,
    COUNT(*) AS total_ingested_records,
    COUNT(DISTINCT source_job_id) AS unique_job_ids,
    COUNT(DISTINCT company_name) AS unique_companies,
    ROUND(SUM(CASE WHEN has_description THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS description_completeness_pct,
    ROUND(SUM(CASE WHEN salary_min IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS salary_transparency_pct,
    MIN(collected_at) AS earliest_ingested,
    MAX(collected_at) AS latest_ingested
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY source
ORDER BY total_ingested_records DESC;

