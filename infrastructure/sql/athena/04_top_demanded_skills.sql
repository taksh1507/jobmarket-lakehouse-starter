-- 04_top_demanded_skills.sql
-- Top 25 tech skills demanded by the market, computed using the indexed silver_job_skills table.
SELECT
    skill_name,
    skill_category,
    COUNT(DISTINCT canonical_job_id) AS demanding_postings_count,
    ROUND(COUNT(DISTINCT canonical_job_id) * 100.0 / (SELECT COUNT(*) FROM jobmarket_lakehouse.silver_job_postings), 2) AS market_penetration_pct,
    COUNT(DISTINCT company_name) AS hiring_companies_count
FROM jobmarket_lakehouse.silver_job_skills
GROUP BY skill_name, skill_category
ORDER BY demanding_postings_count DESC
LIMIT 25;

