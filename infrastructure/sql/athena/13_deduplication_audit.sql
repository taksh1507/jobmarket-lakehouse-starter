-- 13_deduplication_audit.sql
-- Idempotency verification: Verifies zero duplicate canonical keys exist in silver_job_postings.
SELECT
    canonical_job_id,
    source,
    COUNT(*) AS instance_count,
    COUNT(DISTINCT content_hash) AS distinct_hash_versions,
    MIN(collected_at) AS first_collected_at,
    MAX(collected_at) AS latest_collected_at
FROM jobmarket_lakehouse.silver_job_postings
GROUP BY canonical_job_id, source
HAVING COUNT(*) > 1
ORDER BY instance_count DESC;

