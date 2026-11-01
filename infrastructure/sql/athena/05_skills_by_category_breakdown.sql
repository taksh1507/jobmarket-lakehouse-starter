-- 05_skills_by_category_breakdown.sql
-- Aggregate market skill demand categorized by domain.
SELECT
    skill_category,
    COUNT(DISTINCT skill_name) AS distinct_skills_tracked,
    COUNT(*) AS total_skill_mentions,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS category_share_pct
FROM jobmarket_lakehouse.silver_job_skills
GROUP BY skill_category
ORDER BY total_skill_mentions DESC;

