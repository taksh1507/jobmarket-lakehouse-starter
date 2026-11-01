-- 03_top_hiring_companies.sql
-- Top employers ranked by volume of active job postings.
SELECT
    company_name,
    COUNT(*) AS total_openings,
    COUNT(DISTINCT job_title) AS distinct_titles,
    COUNT(CASE WHEN workplace_type = 'REMOTE' THEN 1 END) AS remote_openings,
    ROUND(COUNT(CASE WHEN workplace_type = 'REMOTE' THEN 1 END) * 100.0 / COUNT(*), 2) AS remote_pct,
    COUNT(DISTINCT source) AS provider_count,
    ARRAY_JOIN(ARRAY_AGG(DISTINCT source), ', ') AS sourcing_channels
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY company_name
HAVING COUNT(*) >= 1
ORDER BY total_openings DESC, company_name ASC
LIMIT 30;

