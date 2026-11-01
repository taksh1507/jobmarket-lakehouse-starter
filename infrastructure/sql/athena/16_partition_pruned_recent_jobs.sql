-- 16_partition_pruned_recent_jobs.sql
-- Cost-optimized query exploiting Iceberg partition pruning on (source, months(posted_at)).
-- Scans only the target source ('himalayas') and recent monthly partition (October 2026+),
-- preventing full table scan charges and achieving sub-second latency.
SELECT
    canonical_job_id,
    source,
    company_name,
    job_title,
    location,
    salary_min,
    salary_max,
    salary_currency,
    posted_at,
    job_url
FROM jobmarket_lakehouse.silver_job_postings
WHERE source = 'himalayas'
  AND posted_at >= TIMESTAMP '2026-10-01 00:00:00'
ORDER BY posted_at DESC
LIMIT 50;
