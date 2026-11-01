-- 08_highest_paying_tech_skills.sql
-- Benchmark technical skills associated with the highest average maximum salaries in USD.
-- FINOPS / ANALYTICAL INTEGRITY:
-- 1. Evaluates verified annualized compensation to incorporate hourly/monthly tech roles.
-- 2. Restricts benchmark to a common currency (USD) to avoid currency-skewed averages.
SELECT
    s.skill_name,
    s.skill_category,
    p.salary_currency AS currency,
    COUNT(DISTINCT p.canonical_job_id) AS sample_postings,
    ROUND(AVG(COALESCE(p.salary_max_annualized, p.salary_max)), 0) AS avg_max_salary,
    ROUND(APPROX_PERCENTILE(COALESCE(p.salary_max_annualized, p.salary_max), 0.50), 0) AS median_salary
FROM jobmarket_lakehouse.silver_job_skills s
JOIN jobmarket_lakehouse.silver_job_postings p
    ON s.canonical_job_id = p.canonical_job_id
WHERE p.salary_currency = 'USD'
  AND (p.salary_max_annualized IS NOT NULL OR p.salary_max IS NOT NULL)
  AND (p.salary_normalization_status IS NULL OR p.salary_normalization_status IN ('VERIFIED_ANNUAL', 'ANNUALIZED_FROM_HOURLY', 'ANNUALIZED_FROM_MONTHLY', 'ANNUALIZED_FROM_WEEKLY', 'ANNUALIZED_FROM_DAILY'))
GROUP BY s.skill_name, s.skill_category, p.salary_currency
HAVING COUNT(DISTINCT p.canonical_job_id) >= 1
ORDER BY avg_max_salary DESC
LIMIT 20;
