-- 11_operational_source_reliability.sql
-- Operational health, success rates, latency, and ingestion volume from silver_ingestion_runs.
SELECT
    source,
    COUNT(*) AS total_pipeline_runs,
    SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_runs,
    ROUND(SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS success_rate_pct,
    SUM(raw_records) AS total_raw_records_received,
    SUM(valid_records) AS total_valid_records_promoted,
    SUM(quarantined_records) AS total_quarantined_records,
    ROUND(AVG(processing_duration_seconds), 2) AS avg_duration_sec,
    MAX(collection_timestamp) AS last_successful_run
FROM jobmarket_lakehouse.silver_ingestion_runs
GROUP BY source
ORDER BY total_pipeline_runs DESC;

