# Existing AWS Gold data

This deployment uses the existing AWS/PySpark Bronze–Silver–Gold pipeline.
The React dashboard is additional to the preserved Streamlit application.
The optional `jobmarket.live.refresh` collector remains disabled.

Verified November 14, 2026 using the existing `jobmarket` profile:

- Region: `us-east-1`
- Bucket: `jobmarket-lakehouse-dev-3ef1081d`
- Manifest: `gold/latest_generation.json`
- Generation: `gold_gen_1793623841_682652`
- Created: `2026-11-02T12:50:41.043543+00:00` (shown as stale)
- Ten valid datasets; 484 postings, 231 companies, 369 skills.

The previous cloud workspace's missing credentials were specific to that
workspace. Local AWS authentication and the existing S3 deployment work.
Only STS identity and S3 read operations were used; no cloud data was changed.

```bash
python scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d --region us-east-1
JOBMARKET_DATA_MODE=live python -m uvicorn api.main:app --host 127.0.0.1 --port 8010
# Separate process: read-only S3 polling, not ingestion
python scripts/refresh_dashboard_gold.py --profile jobmarket --interval 300
# Separate terminal
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

See [Publication](PUBLICATION.md) for verified Windows commands, the local
Python DLL workaround, service startup/restart, authentication and TLS.

## Promotion and consistency

Sync validates Parquet and semantic contracts for all ten marts, compares byte
sizes and row counts with the committed manifest, pins S3 object versions,
checks for concurrent changes, then atomically replaces `current.json`.
Each sync uses a unique immutable directory. Failures preserve the prior
pointer; re-sync never removes a reader's directory. OS locks prevent overlap.

The legacy manifest contains counts/sizes, without cryptographic artifact
binding. For this generation sync also rejects objects newer than the manifest
and verifies version/ETag stability. An exact same-second concurrent legacy
overwrite cannot be cryptographically excluded by that old contract.
A narrow publisher metadata fix records artifact SHA-256 and S3 version IDs
for future normal pipeline runs, without changing analytical calculations
or running the pipeline now. Future syncs use exact versions and hashes.
This legacy limitation remains explicit; current totals/rankings were
independently reconciled.

The API detects pointer changes and swaps a complete validated bundle without
restart. Requests retain their bundle; invalid candidates retain the last good
bundle. Live mode refuses demo fallback. Empty datasets retain declared schemas;
missing salary values remain null and currencies remain separate.

## Evidence and operations

`/health/live`, `/health/ready`, and `/api/v1/dashboard` were checked against
the downloaded manifest and Parquet files. See
[reconciliation](../reports/dashboard-real-reconciliation.json),
[integration evidence](../reports/dashboard-integration.md), and
[desktop screenshot](screenshots/s3-real-1672.png).

`/api/v1/sync/status` exposes last attempt/success, error category and backoff;
tracebacks remain in server logs. Freshness uses the generation timestamp.
Monitoring remains distinct; unsupported historical uptime, p95 and validated
record counts remain N/A. Browser refresh reads the API only.
