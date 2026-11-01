# JobMarket Lakehouse — S3 Ingestion & Lakehouse Storage Guide

This document describes the cloud storage architecture, partitioning conventions, SHA-256 integrity checks, and CLI usage for **Stage 2 S3 Ingestion**.

---

## 1. S3 Lakehouse Prefix Layout

The Lakehouse uses structured Hive-compatible partitioning:

```
s3://<lakehouse-bucket>/
│
├── bronze/                      # Immutable raw vendor payloads
│   └── source=<source>/
│       └── year=<YYYY>/
│           └── month=<MM>/
│               └── day=<DD>/
│                   └── run_id=<uuid>/
│                       └── payload.json
│
├── manifests/                   # Audit manifests for bronze uploads
│   └── source=<source>/
│       └── year=<YYYY>/
│           └── month=<MM>/
│               └── day=<DD>/
│                   └── run_id=<uuid>/
│                       └── manifest.json
│
├── silver/                      # Clean, deduplicated, standardized records
│   └── source=<source>/
│       └── year=<YYYY>/
│           └── month=<MM>/
│               └── day=<DD>/
│                   └── <source>_<run_id>.json
│
├── gold/                        # Aggregated analytical marts
│   ├── skill_demand/
│   ├── hiring_trends/
│   └── source_reliability/
│
├── checkpoints/                 # Orchestration & CDC delta markers
├── logs/                        # Operational logs and verification reports
│   └── reports/
└── athena-results/              # Ephemeral Athena query result spillover
```

---

## 2. Integrity Verification & Manifest Specification

Every Bronze upload executes **read-after-write verification**:
1. Computes the payload SHA-256 hash in memory.
2. Performs S3 `PutObject` with metadata headers (`sha256`, `run-id`, `source`).
3. Calls S3 `HeadObject` immediately to verify exact byte count.
4. Generates a standalone JSON audit manifest:

```json
{
  "run_id": "8f3b2a9e10c2",
  "source": "greenhouse",
  "collection_timestamp": "2026-11-01T11:00:00+00:00",
  "record_count": 19,
  "payload_checksum": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "s3_bucket": "jobmarket-lakehouse-dev-a1b2c3d4",
  "s3_object_key": "bronze/source=greenhouse/year=2026/month=11/day=01/run_id=8f3b2a9e10c2/payload.json",
  "s3_uri": "s3://jobmarket-lakehouse-dev-a1b2c3d4/bronze/source=greenhouse/...",
  "manifest_key": "manifests/source=greenhouse/year=2026/month=11/day=01/run_id=8f3b2a9e10c2/manifest.json",
  "schema_version": "1.0.0",
  "processing_duration_seconds": 0.842,
  "http_status": 200,
  "content_type": "application/json",
  "upload_status": "SUCCESS",
  "verified_at": "2026-11-01T11:00:01.234567+00:00"
}
```

---

## 3. CLI Ingestion Usage

### Pre-flight Health Check
```powershell
# Validate S3 bucket accessibility and permissions
python -m jobmarket storage-check --backend s3 --bucket <bucket-name>

# Local filesystem check
python -m jobmarket storage-check --backend local
```

### Ingestion Execution
```powershell
# Ingest single verified source to S3
python -m jobmarket ingest --source greenhouse --storage s3 --bucket <bucket-name>

# Ingest all verified working sources to S3
python -m jobmarket ingest --all-working --storage s3 --bucket <bucket-name>

# Ingest to local filesystem
python -m jobmarket ingest --source greenhouse --storage local
python -m jobmarket ingest --all-working --storage local
```

### Failure Isolation
If one API endpoint experiences throttling or network failure during `--all-working`, the failure is isolated. The CLI records the failure in the summary table while all other working providers complete their S3 upload and Silver normalization successfully.

