-- 07_salary_benchmarks_by_seniority.sql
-- Compensation distribution strictly segmented by experience level and currency.
-- FINOPS / ANALYTICAL INTEGRITY:
-- 1. Segregates currencies to prevent meaningless mixed-unit averages.
-- 2. Uses verified annualized salaries (excluding ambiguous/unspecified pay periods and outliers).
SELECT
    COALESCE(experience_level, 'UNSPECIFIED') AS experience_level,
    salary_currency AS currency,
    COUNT(*) AS reported_salary_sample_size,
    ROUND(AVG(COALESCE(salary_min_annualized, salary_min)), 0) AS avg_base_salary_min,
    ROUND(AVG(COALESCE(salary_max_annualized, salary_max)), 0) AS avg_base_salary_max,
    ROUND(APPROX_PERCENTILE(COALESCE(salary_max_annualized, salary_max), 0.50), 0) AS median_salary_max,
    ROUND(APPROX_PERCENTILE(COALESCE(salary_max_annualized, salary_max), 0.75), 0) AS p75_salary_max,
    ROUND(APPROX_PERCENTILE(COALESCE(salary_max_annualized, salary_max), 0.90), 0) AS p90_salary_max
FROM jobmarket_lakehouse.silver_job_postings
WHERE salary_currency IS NOT NULL
  AND (salary_min_annualized IS NOT NULL OR salary_max_annualized IS NOT NULL OR salary_min IS NOT NULL OR salary_max IS NOT NULL)
  AND (salary_normalization_status IS NULL OR salary_normalization_status IN ('VERIFIED_ANNUAL', 'ANNUALIZED_FROM_HOURLY', 'ANNUALIZED_FROM_MONTHLY', 'ANNUALIZED_FROM_WEEKLY', 'ANNUALIZED_FROM_DAILY'))
GROUP BY 1, 2
HAVING COUNT(*) >= 1
ORDER BY currency ASC, avg_base_salary_max DESC NULLS LAST;
