-- 06_remote_work_adoption.sql
-- Workplace modality distribution across the entire job market.
SELECT
    COALESCE(workplace_type, 'UNSPECIFIED') AS workplace_type,
    COUNT(*) AS total_postings,
    COUNT(DISTINCT company_name) AS companies_offering,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_of_market
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY 1
ORDER BY total_postings DESC;

