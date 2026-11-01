-- 01_total_active_jobs_by_source.sql
-- Aggregate observed job postings and verified active vacancies by API provider.
-- ACCURACY & DATA GOVERNANCE:
-- Distinguishes observed collection volume (total_observed_postings) from source-confirmed active vacancies.
SELECT
    source,
    COUNT(*) AS total_observed_postings,
    COUNT(CASE WHEN posting_status = 'ACTIVE' THEN 1 END) AS source_confirmed_active,
    COUNT(DISTINCT company_name) AS unique_companies,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS market_share_pct,
    MIN(COALESCE(posted_at, collected_at)) AS earliest_observed,
    MAX(COALESCE(posted_at, collected_at)) AS latest_observed
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY source
ORDER BY total_observed_postings DESC;
