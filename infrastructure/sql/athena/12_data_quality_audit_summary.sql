-- 12_data_quality_audit_summary.sql
-- Ingestion data governance metrics from silver_data_quality.
SELECT
    source,
    DATE_TRUNC('day', evaluated_at) AS audit_day,
    ROUND(AVG(quality_score), 2) AS avg_quality_score,
    ROUND(AVG(missing_salary_pct), 1) AS avg_missing_salary_pct,
    ROUND(AVG(missing_skills_pct), 1) AS avg_missing_skills_pct,
    SUM(duplicate_count) AS total_duplicates_detected,
    ROUND(SUM(CASE WHEN pass_threshold THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS sla_pass_pct
FROM jobmarket_lakehouse.silver_data_quality
GROUP BY source, 2
ORDER BY audit_day DESC, avg_quality_score DESC;

