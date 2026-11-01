-- 02_daily_hiring_velocity.sql
-- Daily job postings velocity with day-over-day growth.
WITH daily_counts AS (
    SELECT
        DATE_TRUNC('day', COALESCE(posted_at, collected_at)) AS posting_day,
        COUNT(*) AS total_postings,
        COUNT(DISTINCT company_name) AS unique_employers,
        COUNT(CASE WHEN workplace_type = 'REMOTE' THEN 1 END) AS remote_postings
    FROM jobmarket_lakehouse.silver_job_postings
    GROUP BY 1
)
SELECT
    posting_day,
    total_postings,
    unique_employers,
    remote_postings,
    ROUND(remote_postings * 100.0 / total_postings, 2) AS remote_pct,
    LAG(total_postings, 1) OVER (ORDER BY posting_day) AS previous_day_postings,
    ROUND((total_postings - LAG(total_postings, 1) OVER (ORDER BY posting_day)) * 100.0 /
          NULLIF(LAG(total_postings, 1) OVER (ORDER BY posting_day), 0), 2) AS dod_growth_pct
FROM daily_counts
ORDER BY posting_day DESC;

