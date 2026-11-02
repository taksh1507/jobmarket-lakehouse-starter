# JobMarket Lakehouse — Monitoring & Incident Response Runbook

**Document Version:** 1.0.0  
**Stage:** Stage 7 — Production-Structured Monitoring & Alerting  
**Last Updated:** 2026-11-02  
**Target Audience:** SREs, Data Engineers, Platform Operators  

---

## 1. Quick Start & Operator Daily Checklist

### Running the Monitoring Engine
```bash
# 1. Standard local offline evaluation (default, zero cloud spend)
python scripts/run_monitoring.py --mode offline

# 2. Export diagnostic snapshot to JSON and Markdown
python scripts/run_monitoring.py --mode offline --export

# 3. Output in machine-readable JSON format
python scripts/run_monitoring.py --mode offline --format json

# 4. Output in tabular CSV format
python scripts/run_monitoring.py --mode offline --format csv

# 5. Run synthetic demo scenarios for testing/demoing
python scripts/run_monitoring.py --mode demo
```

---

## 2. Alert Triage & Operator Workflow

```
[ALERT DETECTED]
       │
       ▼
1. Run Local Diagnostics ────► python scripts/run_monitoring.py --mode offline
       │
       ▼
2. Identify Rule & Severity ──► Check docs/ALERT_RULES.md
       │
       ├─► [CRITICAL] ────────► Halt pipelines, inspect metadata, fix immediately
       ├─► [HIGH] ────────────► Rebuild missing mart or re-run bounded ingestion
       └─► [MEDIUM / LOW] ────► Review log traces, monitor next execution
       │
       ▼
3. Acknowledge Alert ─────────► sqlite3 data/monitoring/monitoring_state.db
                                "UPDATE alerts SET state='ACKNOWLEDGED', acknowledged_by='operator' WHERE alert_id='...';"
       │
       ▼
4. Remediate Underlying Cause
       │
       ▼
5. Verify Auto-Resolution ───► python scripts/run_monitoring.py --mode offline
                                (Alert transitions to RESOLVED automatically)
```

---

## 3. Incident Troubleshooting Matrix

| Alert Rule | Typical Root Cause | Diagnostic Steps | Immediate Remediation |
| :--- | :--- | :--- | :--- |
| `RULE_GOLD_MANIFEST_MISSING` | Gold generation was not run or target directory was wiped. | Check `dir data\gold\`. Check `data/gold_metadata.json`. | Run `python -m jobmarket.cli generate-gold`. |
| `RULE_GOLD_NOT_COMMITTED` | Gold generator was terminated mid-run (e.g. OOM, process kill). | Inspect `data/gold/manifest.json` for status. | Delete partial Parquet files and re-run Gold generation. |
| `RULE_GOLD_MART_MISSING` | A specific mart failed transformation. | Compare `data/gold/*.parquet` against the 10 required marts. | Check schema logs; re-execute missing mart generator. |
| `RULE_ICEBERG_SNAPSHOT_MISSING` | Table created but initial commit failed. | Read `warehouse/jobmarket_lakehouse/<table_name>/metadata/*.metadata.json`. | Re-commit Silver records via PyIceberg writer. |
| `RULE_ICEBERG_METADATA_UNREADABLE` | File permission error, incomplete write, or corrupted JSON. | Open latest `.metadata.json` with a JSON parser. | Restore prior version metadata file from metadata directory. |
| `RULE_CHECKPOINT_CORRUPT` | Concurrent write or truncated checkpoint JSON file. | Inspect `data/checkpoints/arbeitnow_checkpoint.json`. | Restore checkpoint from git or last known committed state. |
| `RULE_CHECKPOINT_REGRESSED` | System clock jump or erroneous UTC timezone conversion. | Check `last_processed_timestamp` in checkpoint JSON vs `date /t`. | Reset watermark timestamp to match maximum Silver `created_at`. |
| `RULE_PIPELINE_RUN_FAILED` | Upstream API timeout, schema change, or network disconnect. | Review latest `reports/run_*.json` error details. | Verify source API connectivity; run bounded test `--max-records 1`. |
| `RULE_UNAUTHORIZED_SCHEDULED_RUN` | Live GitHub Actions workflow triggered without authorization. | Inspect GitHub Actions run history for unauthorized workflow dispatch. | Ensure `ENABLE_SCHEDULED_INGESTION=false` in repository secrets/vars. |
| `RULE_API_READINESS_FAILURE` | FastAPI started before Gold marts were loaded or validated. | Query `curl http://127.0.0.1:8000/health/ready`. | Re-generate Gold marts, then restart FastAPI. |
| `RULE_DASHBOARD_UNAVAILABLE` | Streamlit process killed or crashed on unhandled exception. | Query `curl http://127.0.0.1:8501/_stcore/health`. | Restart Streamlit: `streamlit run dashboard/app.py`. |
| `RULE_S3_GROWTH_ANOMALY` | Run ingested far more records than bounded limit, or duplicate blobs. | Check S3 bucket object count and size. | Audit raw payload folder; clean up temporary/orphaned test keys. |
| `RULE_UNEXPECTED_ATHENA_ACTIVITY` | Athena query executed outside allowed read-only boundary. | Review AWS Athena query execution history via boto3. | Cancel running query immediately; enforce local DuckDB execution. |

---

## 4. Emergency Fail-Closed Disarming Verification

If any unexpected live AWS activity is suspected:

1. **Verify GitHub Actions Workflow Gate:**
   Open `.github/workflows/scheduled_pipeline.yml` and confirm:
   ```yaml
   env:
     ENABLE_SCHEDULED_INGESTION: "false"
     DRY_RUN: "true"
   ```
2. **Verify Concurrency Mutex:**
   Ensure `concurrency: jobmarket-lakehouse-pipeline` is active with `cancel-in-progress: false`.
3. **Verify Local Monitoring State:**
   ```bash
   python scripts/run_monitoring.py --mode offline
   ```
   Ensure `[PIPELINE] Fail-Closed Scheduling Safety Gate` outputs `PASS`.

---

## 5. Routine Maintenance & Database Pruning

The monitoring SQLite database (`data/monitoring/monitoring_state.db`) maintains alert history and diagnostic snapshots. To inspect or prune old snapshots:

```bash
# View current alert state count
python -c "import sqlite3; c=sqlite3.connect('data/monitoring/monitoring_state.db'); print(c.execute('SELECT count(*), state FROM alerts GROUP BY state').fetchall())"

# Prune snapshots older than 30 days
python -c "import sqlite3; c=sqlite3.connect('data/monitoring/monitoring_state.db'); c.execute(\"DELETE FROM monitoring_snapshots WHERE timestamp < datetime('now', '-30 days')\"); c.commit()"
```
