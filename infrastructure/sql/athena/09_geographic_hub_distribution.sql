-- 09_geographic_hub_distribution.sql
-- Geographic distribution of tech roles across metro regions.
SELECT
    COALESCE(NULLIF(location, ''), 'Remote / Unspecified') AS location,
    COUNT(*) AS total_postings,
    COUNT(DISTINCT company_name) AS hiring_companies,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM jobmarket_lakehouse.silver_job_postings), 2) AS pct_of_all_postings
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY 1
ORDER BY total_postings DESC
LIMIT 25;

