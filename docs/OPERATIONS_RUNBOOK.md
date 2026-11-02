# JobMarket Lakehouse — Production Operations & Incident Runbook

**Document Version:** 1.0.0  
**Last Updated:** 2026-11-02T16:06:00+05:30  
**Scope:** Operational monitoring, failure recovery, inspection, and emergency procedures for JobMarket Lakehouse on AWS.

---

## 1. Quick Reference & System Health Verification

### A. Health Check Checklist
1. **GitHub Actions Run Status:** View latest runs on [GitHub Actions](https://github.com/taksh1507/jobmarket-lakehouse-starter/actions). Check if recent runs report `SUCCESS`.
2. **Athena Analytics Availability:** Run interactive verification query:
   ```sql
   SELECT source, COUNT(*) AS active_jobs, MAX(collected_at) AS latest_sync
   FROM jobmarket_lakehouse.silver_job_postings
   GROUP BY source
   ORDER BY active_jobs DESC;
   ```
3. **Gold Freshness Check:** Inspect `gold/latest_generation.json` in S3:
   ```bash
   aws s3 cp s3://jobmarket-lakehouse-dev-3ef1081d/gold/latest_generation.json - --profile jobmarket
   ```
   Verify that `status == "COMMITTED"` and `datasets_count == 10`.

---

## 2. How to Inspect a Failed Pipeline Run

### Step 1: Capture GitHub Actions Run Logs
```bash
# List recent runs for the workflow
gh run list --repo taksh1507/jobmarket-lakehouse-starter --limit 5

# View failure log for a specific run ID
gh run view <RUN_ID> --repo taksh1507/jobmarket-lakehouse-starter --log-failed
```

### Step 2: Download Execution Audit Artifacts
Every workflow run uploads `controlled-run-artifacts` or `pipeline-run-reports` containing:
- `data/reports/pipeline_run_<RUN_ID>.json`: Contains detailed stage timestamps, records processed, and `metrics.error_category`.
- `data/checkpoints/checkpoint_<RUN_ID>.json`: Contains intermediate state captured up to the failure point.

```bash
gh run download <RUN_ID> --repo taksh1507/jobmarket-lakehouse-starter -D data/debug_artifacts
```

### Step 3: Identify Error Category
Inspect `metrics.error_category` in the JSON report:
- `NETWORK_API_ERROR`: Provider API throttled (429) or timed out (503). Action: Automatic backoff/retry handles transient errors; inspect provider status page if persistent.
- `SCHEMA_EXTRACTION_ERROR`: Provider changed API payload structure. Action: Review raw JSON payload in S3 Bronze; update extraction adapter.
- `DATA_QUALITY_GATE_ERROR`: Data quality score fell below threshold (75%). Action: Inspect `silver_data_quality` table for missing fields or malformed records.
- `ICEBERG_COMMIT_ERROR`: S3 or Glue metadata conflict during snapshot commit. Action: Verify OCC snapshot lineage; re-run orchestrator.
- `GOLD_MART_ERROR`: Parquet serialization or S3 upload failure during Gold compilation. Action: Check S3 permissions and rerun Gold stage from checkpoint.

---

## 3. How to Inspect Bronze Manifests & Raw Payloads

```bash
# List Bronze payloads for a specific source and date
aws s3 ls s3://jobmarket-lakehouse-dev-3ef1081d/bronze/source=arbeitnow/year=2026/month=11/day=02/ --profile jobmarket

# Inspect the Ingestion Manifest
aws s3 cp s3://jobmarket-lakehouse-dev-3ef1081d/manifests/source=arbeitnow/year=2026/month=11/day=02/run_id=<RUN_ID>/manifest.json - --profile jobmarket
```

Verify that:
- `record_count`: matches expected count.
- `payload_checksum`: matches sha256 of `payload.json`.
- `http_status`: is `200`.

---

## 4. How to Inspect Silver Iceberg Snapshots

```bash
# Inspect current Iceberg metadata location from Glue
aws glue get-table --database-name jobmarket_lakehouse --name silver_job_postings --profile jobmarket --query "Table.Parameters.metadata_location" --output text

# Inspect the Iceberg Metadata JSON directly
aws s3 cp <METADATA_LOCATION_S3_URI> - --profile jobmarket | jq '.["current-snapshot-id"], .snapshots[-1]'
```

Verify:
- `current-snapshot-id`: is valid and matches the latest committed run.
- `total-records`: reflects expected incremental total.

---

## 5. How to Verify Gold Analytical Freshness

```bash
# Inspect the Gold Generation Manifest
aws s3 cp s3://jobmarket-lakehouse-dev-3ef1081d/gold/latest_generation.json - --profile jobmarket
```

Check:
- `generation_id`: unique generation identifier.
- `status`: `"COMMITTED"`.
- `datasets`: all 10 datasets present with positive record counts.

---

## 6. How to Handle Duplicate Runs & Overlapping Executions

### Safe Concurrency Protection
Both `manual_controlled_ingestion.yml` and `scheduled_pipeline.yml` share the identical concurrency group:
```yaml
concurrency:
  group: jobmarket-lakehouse-pipeline
  cancel-in-progress: false
```
- If a manual run is dispatched while a scheduled run is running, GitHub Actions queues the manual run until the scheduled run finishes.
- Neither run will overwrite or cancel the other in-flight.
- If an accidental duplicate dispatch occurs, cancel the duplicate queued run from the GitHub Actions UI before it starts.

---

## 7. How to Recover from Partial Failures (Runbook Procedures)

### Scenario A: Bronze S3 Upload Succeeded, but Normalization Failed
- **Root Cause:** Schema drift or malformed input.
- **State:** Raw payload exists in Bronze S3; Silver Iceberg tables have NOT been modified.
- **Recovery Procedure:**
  1. Download the raw payload from S3 Bronze.
  2. Test normalization locally using `python -m pytest tests/unit/test_spark_transform.py`.
  3. Fix the parsing rule in `src/jobmarket/spark/transform.py`.
  4. Resume the run from checkpoint using `python -m jobmarket.cli orchestrate resume --run-id <RUN_ID>`.

### Scenario B: Silver Postings Committed, but Gold Compilation Failed
- **State:** Silver Iceberg snapshot is valid at Version $N+1$. Gold marts remain at Version $N$ (or in staging).
- **Recovery Procedure:**
  1. Silver data is safely committed and queryable via Athena.
  2. Inspect the failure reason in Gold mart generation (e.g., S3 timeout or memory).
  3. Run the Gold mart re-compilation locally or via orchestrator:
     ```bash
     python -m jobmarket.cli orchestrate run --sources arbeitnow --sync-catalog
     ```
  4. The orchestrator loads the current Silver snapshot, regenerates all 10 Gold marts, and uploads them with a new `latest_generation.json` manifest.

### Scenario C: Concurrent Iceberg Snapshot Commit Conflict (OCC)
- **State:** Two writers attempted to commit to `silver_job_postings` simultaneously.
- **Recovery Procedure:**
  1. PyIceberg detects snapshot divergence and aborts the second transaction cleanly.
  2. Check Glue table for the winning snapshot.
  3. Re-run the aborted batch; PyIceberg will reload the newly committed base snapshot and reconcile delta records cleanly without duplicate keys.

---

## 8. How to Stop Scheduled Execution Safely (Emergency Shutdown)

If an external API is returning corrupt data or an unexpected issue occurs in production:
1. **Immediate Shutdown:**
   - In GitHub repository settings $\rightarrow$ Secrets and Variables $\rightarrow$ Actions.
   - Delete or set secret `SCHEDULED_LIVE_AUTHORIZED` to `false`.
   - The scheduled pipeline will immediately fail-closed and enforce `DRY-RUN` simulation mode on all subsequent cron triggers.
2. **Disable Workflow in GitHub UI:**
   - Go to Actions $\rightarrow$ Scheduled Lakehouse Pipeline Run $\rightarrow$ Click `...` $\rightarrow$ Disable workflow.

---

## 9. FinOps Cost Estimation & Budget Alerts

- **Daily Operating Budget:** ~\$0.00020 USD per run ($\approx$ ₹0.02 INR).
- **Monthly Spend Expectation:** $\approx$ \$0.05–\$0.10 USD / ₹4.00–₹8.00 INR per month.
- **Workgroup Safety Limit:** Amazon Athena enforces a hard cutoff of **1 GiB per query scan**. Queries exceeding 1 GiB are cancelled automatically by AWS Athena before incurring charges.
- **AWS Budget Threshold:** Alert configured in AWS Budgets at \$1.00 USD. If monthly AWS spend exceeds \$1.00 USD, an alert email is sent to the administrator immediately.

---

## 10. When to Request Manual Administrator Intervention

Request manual intervention from the Principal Data Engineer if:
1. More than 3 consecutive pipeline runs fail with `DATA_QUALITY_GATE_ERROR`.
2. A provider API fundamentally changes authentication (e.g. requires OAuth 2.0 renewal).
3. Total Silver records approach 250,000 postings, requiring evaluation of distributed PySpark migration.
4. AWS IAM role permissions or OIDC trust boundaries need modification.

---

## 11. How to Inspect and Manage Per-Source Incremental Watermarks

Each provider adapter maintains a durable watermark checkpoint in `data/checkpoints/sources/{source}_checkpoint.json`.

### Inspecting a Source Watermark:
```bash
cat data/checkpoints/sources/arbeitnow_checkpoint.json
```
Verify:
- `last_successful_run_id`: matches latest committed pipeline run.
- `last_successful_timestamp`: UTC timestamp of latest successful commit.
- `execution_status`: `"COMMITTED"`.

### Resetting a Source Watermark (Bootstrap Replay):
To force a full re-scan of a source without affecting other providers:
```bash
# Delete source checkpoint to trigger safe bootstrap
rm data/checkpoints/sources/arbeitnow_checkpoint.json
```
The orchestrator will detect the missing checkpoint and safely bootstrap from the source default without duplicate primary keys.

---

## 12. How to Diagnose CDC & Change Classification Discrepancies

If record counts in `silver_job_postings` do not match expectations:
1. **Inspect Ingestion Metrics in Run Report:**
   ```json
   "metrics": {
     "records_fetched": 20,
     "accepted_records_count": 20,
     "inserted_records_count": 7,
     "updated_records_count": 0,
     "unchanged_records_count": 13,
     "rejected_records_count": 0
   }
   ```
2. **Interpret Reconciliation Counts:**
   - `inserted`: Novel canonical IDs ($457 + 7 = 464$).
   - `unchanged`: Overlapping postings where content hash matched existing records.
   - `updated`: Existing canonical IDs where content hash changed and incoming timestamp was newer.
   - `closed`: Explicit provider closure signal observed.
3. **Verify Deduplication Invariance:**
   Query unique canonical IDs in Silver:
   ```python
   # Read Silver postings parquet
   tbl = pq.read_table("data/silver/iceberg/silver_job_postings/data/...")
   assert len(tbl) == len(pc.unique(tbl["canonical_job_id"]))
   ```

---

## 13. How to Execute Iceberg Snapshot Rollback & Maintenance

Refer to [`docs/ICEBERG_MAINTENANCE_STRATEGY.md`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/docs/ICEBERG_MAINTENANCE_STRATEGY.md) for detailed compaction and expiration runbooks.

### Quick Rollback Checklist:
1. Obtain metadata location from Glue:
   ```bash
   aws glue get-table --database-name jobmarket_lakehouse --name silver_job_postings --profile jobmarket --query "Table.Parameters.metadata_location" --output text
   ```
2. Identify desired target snapshot ID from snapshot history in metadata JSON.
3. Set table current snapshot in PyIceberg:
   ```python
   table.manage_snapshots().set_current_snapshot(target_snapshot_id).commit()
   ```
4. Re-run Gold generation to sync analytical marts with the rolled-back snapshot.

