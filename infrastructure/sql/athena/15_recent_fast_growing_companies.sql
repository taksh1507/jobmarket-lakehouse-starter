-- 15_recent_fast_growing_companies.sql
-- Employers with the highest volume of postings added in the last 7 days.
SELECT
    company_name,
    COUNT(*) AS new_postings_7d,
    COUNT(CASE WHEN workplace_type = 'REMOTE' THEN 1 END) AS remote_roles,
    ARRAY_JOIN(ARRAY_AGG(DISTINCT source), ', ') AS sources
FROM jobmarket_lakehouse.silver_job_postings
WHERE collected_at >= CURRENT_TIMESTAMP - INTERVAL '7' DAY
GROUP BY company_name
ORDER BY new_postings_7d DESC
LIMIT 20;

