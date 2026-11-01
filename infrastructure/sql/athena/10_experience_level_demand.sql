-- 10_experience_level_demand.sql
-- Hiring distribution across career stages.
SELECT
    COALESCE(experience_level, 'UNSPECIFIED') AS seniority_level,
    COUNT(*) AS openings_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct,
    COUNT(CASE WHEN workplace_type = 'REMOTE' THEN 1 END) AS remote_openings
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY 1
ORDER BY openings_count DESC;

