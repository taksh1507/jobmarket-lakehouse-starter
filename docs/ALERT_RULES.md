# JobMarket Lakehouse — Alert Rules Catalog

**Document Version:** 1.0.0  
**Stage:** Stage 7 — Production-Structured Monitoring, Observability & Alerting  
**Last Updated:** 2026-11-02  
**Status:** Approved & Implemented  

---

## 1. Overview & Fingerprint Convention

Every alert rule evaluated by the monitoring engine generates alerts with deterministic fingerprints:
$$\text{Fingerprint} = \text{SHA256}(\text{rule\_id} : \text{component} : \text{source} : \text{resource\_id})[:16]$$

This ensures that:
- Repeated violations update the existing alert rather than generating duplicates.
- Alerts automatically transition to `RESOLVED` when the offending condition clears.
- Severity escalations automatically reopen `ACKNOWLEDGED` alerts.

---

## 2. Comprehensive Alert Rules Catalog

### Rule 1: `RULE_GOLD_MANIFEST_MISSING`
- **Subsystem:** `gold`
- **Severity:** `CRITICAL`
- **Trigger:** Neither `data/gold/manifest.json` nor `data/gold_metadata.json` exists on disk.
- **Impact:** Analytics consumers (Streamlit dashboard, FastAPI REST endpoints) cannot verify data provenance and cannot confirm analytical mart publication state.
- **Recommended Action:** Execute `python -m jobmarket.cli generate-gold` to generate verified analytical marts and emit the committed manifest.

---

### Rule 2: `RULE_GOLD_NOT_COMMITTED`
- **Subsystem:** `gold`
- **Severity:** `CRITICAL`
- **Trigger:** Gold manifest exists, but `status` is not `COMMITTED` (e.g. `IN_PROGRESS`, `FAILED`, or missing).
- **Impact:** Downstream analytics may read partially written or inconsistent Parquet tables.
- **Recommended Action:** Inspect Gold generation logs. If generation crashed midway, clean the target directory and re-run Gold generation to completion.

---

### Rule 3: `RULE_GOLD_MART_MISSING`
- **Subsystem:** `gold`
- **Severity:** `HIGH`
- **Trigger:** One or more of the 10 required Gold analytical marts (`gold_daily_hiring_trends`, `gold_company_hiring_volume`, etc.) is absent from `data/gold/`.
- **Impact:** Dashboard pages and API routes querying the missing dataset will return 404 or unprocessable dataset errors.
- **Recommended Action:** Rebuild missing analytical marts using `jobmarket.gold.generator.GoldMartGenerator`.

---

### Rule 4: `RULE_GOLD_INCONSISTENCY`
- **Subsystem:** `gold`
- **Severity:** `HIGH`
- **Trigger:** Negative record counts, inverted salary boundaries ($\text{p75} < \text{p25}$), or negative percentage values detected in Gold Parquet files.
- **Impact:** Corrupted business intelligence metrics, erroneous executive KPI cards, and distorted hiring trend charts.
- **Recommended Action:** Validate Silver source data; re-execute aggregation transformations with schema boundary enforcement.

---

### Rule 5: `RULE_ICEBERG_SNAPSHOT_MISSING`
- **Subsystem:** `iceberg`
- **Severity:** `CRITICAL`
- **Trigger:** An active Silver Iceberg table has `current-snapshot-id == -1` or `snapshots == []` in its metadata.
- **Impact:** The Iceberg table has no committed data snapshots, rendering it unqueryable.
- **Recommended Action:** Inspect ingestion commit logs. Re-commit Silver records via PyIceberg or restore from an earlier valid snapshot ID.

---

### Rule 6: `RULE_ICEBERG_METADATA_UNREADABLE`
- **Subsystem:** `iceberg`
- **Severity:** `CRITICAL`
- **Trigger:** Table metadata JSON file is missing, corrupt, has invalid syntax, or specifies an unsupported `format-version`.
- **Impact:** Full failure of Silver table read operations; catalog cannot locate data files.
- **Recommended Action:** Restore table metadata from the latest valid `.metadata.json` version file in `warehouse/<db>/<tbl>/metadata/`.

---

### Rule 7: `RULE_CHECKPOINT_CORRUPT`
- **Subsystem:** `checkpoint`
- **Severity:** `HIGH`
- **Trigger:** Checkpoint file is unparseable JSON, missing required fields (`checkpoint_version`, `status`), or schema version is unsupported.
- **Impact:** Pipeline cannot determine incremental watermark; risk of duplicate record fetching or failed delta extraction.
- **Recommended Action:** Validate or restore checkpoint file (`data/checkpoints/<source>_checkpoint.json`) from latest committed backup.

---

### Rule 8: `RULE_CHECKPOINT_REGRESSED`
- **Subsystem:** `checkpoint`
- **Severity:** `CRITICAL`
- **Trigger:** Checkpoint watermark timestamp is set in the future relative to current UTC time.
- **Impact:** Future incremental ingestion runs will skip all incoming records whose timestamps are older than the corrupted future watermark.
- **Recommended Action:** Clamp checkpoint watermark to the latest confirmed Silver `created_at` timestamp.

---

### Rule 9: `RULE_PIPELINE_RUN_FAILED`
- **Subsystem:** `pipeline`
- **Severity:** `HIGH`
- **Trigger:** Latest pipeline run report in `reports/` indicates a status other than `SUCCESS` (e.g. `FAILED`, `ABORTED`).
- **Impact:** Ingestion did not complete cleanly; raw records may not have been committed to Silver Iceberg tables.
- **Recommended Action:** Inspect run report error traces; verify network connectivity, API provider schemas, and retry bounded ingestion.

---

### Rule 10: `RULE_UNAUTHORIZED_SCHEDULED_RUN`
- **Subsystem:** `pipeline`
- **Severity:** `CRITICAL`
- **Trigger:** A live scheduled GitHub Actions run is detected without explicit pre-authorized token / workflow dispatch approval.
- **Impact:** Security boundary violation; unauthorized AWS ingestion activity and potential cloud cost accumulation.
- **Recommended Action:** Immediately disarm workflow schedule in `.github/workflows/scheduled_pipeline.yml` (`ENABLE_SCHEDULED_INGESTION=false`); review GitHub Actions audit logs.

---

### Rule 11: `RULE_DATA_QUALITY_BELOW_THRESHOLD`
- **Subsystem:** `pipeline`
- **Severity:** `HIGH`
- **Trigger:** Pipeline data quality validation score falls below the mandatory contract floor ($<75.0\%$).
- **Impact:** Substandard raw records ingested or rejected; potential degradation of downstream analytics.
- **Recommended Action:** Inspect raw payload schema drift from source; verify field mappings in adapter.

---

### Rule 12: `RULE_REJECTION_RATE_HIGH`
- **Subsystem:** `pipeline`
- **Severity:** `MEDIUM`
- **Trigger:** Record rejection rate during transformation exceeds $25.0\%$.
- **Impact:** Data loss from source; possible breaking upstream schema changes by the ATS/job board provider.
- **Recommended Action:** Inspect rejected records in quarantine or Bronze raw logs; update field extraction parsers.

---

### Rule 13: `RULE_SOURCE_FRESHNESS_WARNING`
- **Subsystem:** `source`
- **Severity:** `LOW` (or `INFO` when schedule is disarmed)
- **Trigger:** No new records or runs detected from an active source for $>48$ hours.
- **Impact:** Downstream dashboards show aging job market postings.
- **Recommended Action:** If scheduled ingestion is disarmed by policy, this is normal operational posture. If ingestion is active, check upstream API availability.

---

### Rule 14: `RULE_API_READINESS_FAILURE`
- **Subsystem:** `api`
- **Severity:** `HIGH`
- **Trigger:** FastAPI service `/health/ready` probe returns HTTP 503 or datasets fail validation.
- **Impact:** API consumers receive HTTP 503 Service Unavailable errors; cannot serve analytical endpoints.
- **Recommended Action:** Verify Gold Parquet datasets are present and committed in `data/gold/`; trigger reload via API service.

---

### Rule 15: `RULE_DASHBOARD_UNAVAILABLE`
- **Subsystem:** `dashboard`
- **Severity:** `MEDIUM`
- **Trigger:** Streamlit application is unresponsive or `/_stcore/health` probe fails when the dashboard is expected to be running.
- **Impact:** Interactive users and portfolio evaluators cannot access visual insights.
- **Recommended Action:** Restart Streamlit server using `streamlit run dashboard/app.py`.

---

### Rule 16: `RULE_S3_GROWTH_ANOMALY`
- **Subsystem:** `finops`
- **Severity:** `MEDIUM`
- **Trigger:** S3 bucket storage footprint grows by $>25\%$ AND $>5.0$ MB within a single run window.
- **Impact:** Unplanned cloud storage accumulation; risk of storage budget overruns.
- **Recommended Action:** Audit Bronze raw payloads and Iceberg snapshot expiration policies to prune orphaned files.

---

### Rule 17: `RULE_UNEXPECTED_ATHENA_ACTIVITY`
- **Subsystem:** `finops`
- **Severity:** `CRITICAL`
- **Trigger:** Paid Athena query executions detected ($>\$0.00$ spend).
- **Impact:** Financial policy breach; non-zero query billing.
- **Recommended Action:** Kill active Athena queries; enforce local DuckDB or precompiled Gold Parquet query execution.

---

### Rule 18: `RULE_MONITORING_EVIDENCE_STALE`
- **Subsystem:** `pipeline`
- **Severity:** `LOW`
- **Trigger:** Monitoring diagnostic snapshots have not been executed or refreshed for $>96$ hours.
- **Impact:** Operational visibility degradation; health state reflects outdated platform conditions.
- **Recommended Action:** Execute `python scripts/run_monitoring.py --mode offline` to capture a fresh diagnostic snapshot.

---

### Rule 19: `RULE_MONITORING_COLLECTOR_FAILURE`
- **Subsystem:** `pipeline`
- **Severity:** `MEDIUM`
- **Trigger:** An internal exception occurs inside a monitoring collector during telemetry gathering.
- **Impact:** Partial platform observability; one or more checks could not be computed.
- **Recommended Action:** Review collector exception stack trace in monitoring logs; verify underlying metadata file permissions.

---

### Rule 20: `RULE_NO_VALIDATED_LOCAL_GENERATION`
- **Subsystem:** `gold`
- **Severity:** `MEDIUM`
- **Trigger:** Local Gold datasets were loaded without validation against the schema contract registry.
- **Impact:** Analytics consumers may operate on unvalidated Parquet schemas.
- **Recommended Action:** Run `jobmarket.gold.validator.validate_all_gold_datasets` to verify schema conformity.
