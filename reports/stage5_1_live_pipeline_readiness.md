# JobMarket Lakehouse — Stage 5.1: Controlled Live Pipeline Readiness & Deployment Preparation Report

**Role:** Senior AWS Cloud Architect, Data Engineer, DevOps Engineer & FinOps Specialist  
**Evaluation Date:** 2026-11-02  
**Target AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**IAM Role (OIDC):** `arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role`  
**S3 Target Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Glue Database:** `jobmarket_lakehouse`  
**Athena Workgroup:** `jobmarket_analytics`  
**GitHub Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Status:** VALIDATED & READY FOR CONTROLLED STAGE 5.2 (Awaiting Approval)

---

## 1. Architecture Readiness

The JobMarket Lakehouse architecture operates on a standard Medallion pattern:
$$\text{Recruitment APIs} \longrightarrow \text{Bronze (Raw JSON S3)} \longrightarrow \text{Silver (Apache Iceberg v2)} \longrightarrow \text{Gold (Parquet Analytical Marts)} \longrightarrow \text{AWS Glue / Athena}$$

### Key Architectural Invariants:
1. **Bronze Immutability:** Raw payloads written to cryptographically partitioned S3 keys:
   `bronze/source=<src>/year=<yyyy>/month=<mm>/day=<dd>/run_id=<id>/payload.json`.
2. **Silver ACID Guarantees:** Apache Iceberg format v2 managed with atomic snapshot commits and optimistic concurrency control (OCC) registered in AWS Glue Data Catalog.
3. **Gold Analytical Aggregations:** 10 dimensional and fact data marts derived directly from deduplicated Silver Iceberg records.
4. **Athena Serverless Analytics:** 16 SQL analytics queries validated on Athena Engine 3 with enforced 1.0 GB query scan limits.
5. **Least-Privilege Ephemeral Auth:** GitHub Actions assumes `jobmarket-github-actions-pipeline-role` via OpenID Connect (OIDC) with zero static credentials stored.

---

## 2. Existing Pipeline Implementation Status

A comprehensive codebase audit distinguished verified cloud-compatible components from local/simulated logic:

| Component | Code Location | Mode / Implementation | Cloud Compatibility Status |
| :--- | :--- | :--- | :--- |
| **Source Adapters** | `src/jobmarket/adapters/` | 8 operational REST API adapters (`aiohttp`) | **VERIFIED** (Live API queries tested) |
| **Bronze Ingestion** | `src/jobmarket/ingestion/engine.py` | S3 / Local storage writers with checksums | **VERIFIED** (`S3StorageBackend` cloud-tested) |
| **S3 Storage Layer** | `src/jobmarket/storage/s3.py` | `boto3.client('s3')` with TLS enforcement | **VERIFIED** (Read/List verified via OIDC) |
| **Silver Iceberg Transform** | `src/jobmarket/spark/transform.py` | PyArrow & Pandas normalization & deduplication | **VERIFIED** (92 unit tests passing) |
| **Iceberg Catalog Commits** | `scripts/deploy_stage3_to_s3_and_glue.py` | `pyiceberg.catalog.glue.GlueCatalog` | **VERIFIED** (4 Iceberg tables live in AWS Glue) |
| **Gold Mart Generation** | `src/jobmarket/spark/gold.py` | PyArrow analytical dataset aggregations | **VERIFIED** (10 Gold tables live in AWS Glue) |
| **Pipeline Orchestrator** | `src/jobmarket/orchestration/` | Multi-stage coordinator with checkpointing | **READY** (Enhanced with `--max-records` bounds) |
| **Athena Analytics** | `sql/queries/` | 16 SQL queries on `jobmarket_analytics` | **VERIFIED** (Static DuckDB & live engine v3) |
| **Scheduled Workflow** | `.github/workflows/scheduled_pipeline.yml` | Daily cron (`0 6 * * *`) | **DRY-RUN ONLY** (Live ingestion disabled) |
| **Controlled Workflow** | `.github/workflows/manual_controlled_ingestion.yml` | Manual `workflow_dispatch` with dual gates | **PREPARED** (Staged, awaiting approval) |

---

## 3. AWS Write Permission Findings

The current IAM permissions policy attached to `jobmarket-github-actions-pipeline-role` was evaluated against live pipeline write requirements:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3LakehouseBucketOperations",
      "Effect": "Allow",
      "Action": ["s3:GetBucketLocation", "s3:ListBucket", "s3:ListBucketMultipartUploads"],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d"
    },
    {
      "Sid": "S3LakehouseObjectOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:PutObject",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d/*"
    },
    {
      "Sid": "GlueCatalogLakehouseAccess",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase", "glue:GetDatabases",
        "glue:GetTable", "glue:GetTables", "glue:UpdateTable",
        "glue:BatchCreatePartition", "glue:GetPartition", "glue:GetPartitions", "glue:BatchGetPartition"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:163362******:catalog",
        "arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse",
        "arn:aws:glue:us-east-1:163362******:table/jobmarket_lakehouse/*"
      ]
    },
    {
      "Sid": "AthenaAnalyticsWorkgroupAccess",
      "Effect": "Allow",
      "Action": [
        "athena:StartQueryExecution", "athena:StopQueryExecution",
        "athena:GetQueryExecution", "athena:GetQueryResults", "athena:GetWorkGroup"
      ],
      "Resource": "arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics"
    }
  ]
}
```

### Permission Audit Findings:
1. **S3 Bronze Writes:** `s3:PutObject` and `s3:GetObject` are allowed on `jobmarket-lakehouse-dev-3ef1081d/*`. $\rightarrow$ **SUFFICIENT**.
2. **S3 Silver Iceberg Writes:** PyIceberg writes Parquet data files, manifest `.avro` files, and `metadata.json` files via `s3:PutObject`. $\rightarrow$ **SUFFICIENT**.
3. **`s3:DeleteObject` Analysis:** Normal Iceberg append/overwrite snapshot commits **do not delete objects**; they append new files and update catalog metadata pointers. Incomplete uploads are aborted via S3 lifecycle policies (`abort-incomplete-multipart-uploads` after 7 days). Therefore, `s3:DeleteObject` is **NOT required** for controlled live execution, preserving historical data safety.
4. **Glue Catalog Updates:** Updating existing Iceberg metadata locations and Gold schemas requires `glue:UpdateTable`. `glue:UpdateTable` is explicitly allowed on all tables under `jobmarket_lakehouse`. Since all 14 tables are already provisioned, `glue:CreateTable` is not needed. $\rightarrow$ **SUFFICIENT**.
5. **No IAM Policy Changes Needed:** The policy is completely adequate for Stage 5.2 execution.

---

## 4. Iceberg and Glue Compatibility

### Live Iceberg Table Status:
- `silver_job_postings`: Location `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_job_postings`, current metadata `00003-1c3186e3...json`.
- `silver_job_skills`: Location `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_job_skills`, current metadata `00002-ee419aa5...json`.
- `silver_ingestion_runs`: Location `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_ingestion_runs`, current metadata `00002-91c7b777...json`.
- `silver_data_quality`: Location `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_data_quality`, current metadata `00002-aa17b850...json`.

### Commit Safety & Concurrency Control:
1. **Optimistic Concurrency Control (OCC):** PyIceberg `GlueCatalog` sends `glue:UpdateTable` with `PreviousMetadataLocation`. If a concurrent write occurs, AWS Glue rejects the commit with `ConcurrentModificationException`.
2. **Snapshot History Retention:** Previous snapshots (`00001`, `00002`, `00003`) remain intact in S3. If a commit fails or is aborted, the Glue table pointer remains on the prior valid snapshot with zero corruption.
3. **Idempotent Merge:** Incoming postings are deduplicated against existing snapshot records using `canonical_job_id = f"{source}_{source_job_id}"` and `content_hash`. Duplicate postings will not inflate table counts.

---

## 5. Gold Mart Refresh Validation & Publication Strategy

### Analytical Schema Compatibility:
- All 10 Gold marts are derived directly from the consolidated Silver records.
- Currency normalization (converting EUR/GBP to USD via fixed rates) and salary period conversions (hourly/monthly to annual) are computed deterministically prior to aggregation.
- Deduplication prevents duplicate jobs from being double-counted in hiring trends or company volumes.

### Safe Publication Strategy:
To prevent partial or corrupt marts in S3:
1. **Stage 1 (Local/Staged Assembly):** Generate all 10 Parquet datasets and evaluate record counts and non-null constraints.
2. **Stage 2 (Validation):** Confirm row counts $> 0$ and verify schema types match the Glue catalog definitions.
3. **Stage 3 (Atomic Upload):** Upload validated Parquet files to `gold/<mart_name>/<mart_name>.parquet`.
4. **Stage 4 (Rollback Safety):** S3 bucket versioning is enabled on `jobmarket-lakehouse-dev-3ef1081d`. If an upload encounters an error, previous object versions can be restored immediately.

---

## 6. Manual Execution Plan (Stage 5.2 Controlled Run)

### Target Run Parameters:
- **Selected Job Source:** `arbeitnow` (clean public tech jobs REST API, no API token required, highly stable).
- **Record Bound:** Hard limit of **maximum 20 records** enforced by `--max-records 20`.
- **Run Identifier:** `live_ctrl_<timestamp>_<uuid>`.
- **Concurrency Group:** `jobmarket-lakehouse-pipeline` (prevents overlapping pipeline runs).
- **Execution Mode:** Manual trigger via `.github/workflows/manual_controlled_ingestion.yml`.
- **Dual-Confirmation Safety Gate:** Requires `confirm_live_execution = true` AND `dry_run = false` to assume AWS write credentials; otherwise falls back to dry-run simulation.

---

## 7. Data Quality & Recovery Plan

### Automated Quality Checks (Quality Gate):
- **DQ-001:** Missing Source Identifier (`source_job_id` null or empty) $\rightarrow$ Critical
- **DQ-002:** Missing Job Title (`job_title` null or empty) $\rightarrow$ Critical
- **DQ-003:** Invalid Job URL (malformed scheme or host) $\rightarrow$ Warning
- **DQ-004:** Invalid Timestamps (`posted_at` in the future) $\rightarrow$ Error
- **DQ-005:** Duplicate Source Job ID $\rightarrow$ Deduplicated
- **DQ-006:** Salary Range Inconsistencies (`min > max` or negative) $\rightarrow$ Warning
- **DQ-007:** Invalid Currency Codes $\rightarrow$ Warning
- **Quality Score Gate:** Average quality score must exceed **75.0%**; otherwise pipeline halts before Gold publication.

### Recovery Procedures:
| Stage Failure | Impact | Automated Recovery Action |
| :--- | :--- | :--- |
| **Bronze Failure** | Raw API timeout | Exponential retry with jitter; isolated to single source; zero partial files committed. |
| **Silver Failure** | Transformation error | Iceberg transaction aborted; Glue `metadata_location` pointer remains unchanged. |
| **Gold Failure** | Aggregation error | Staging check halts publication; live S3 Gold tables remain untouched. |

---

## 8. FinOps Cost Assessment for Controlled Run

Calculated infrastructure cost for one controlled live execution (1 source, 20 records):

| Service | Operation | Quantity | Unit Price | Estimated Cost |
| :--- | :--- | :--- | :--- | :--- |
| **Amazon S3** | `PUT` Requests (Bronze, Silver, Gold) | ~26 requests | \$0.005 / 1,000 requests | \$0.00013 |
| **Amazon S3** | Standard Storage | ~150 KB | \$0.023 / GB-month | < \$0.00001 |
| **AWS Glue** | Catalog Updates (`UpdateTable`) | 14 requests | First 1,000,000 requests free | \$0.00000 |
| **GitHub Actions** | Ubuntu Linux Runner | ~45 seconds | 2,000 free minutes/month | \$0.00000 |
| **Amazon Athena** | Post-run verification query | ~2 MB scanned | \$5.00 / TB scanned | \$0.00001 |
| **Compute** | EC2 / EMR / Glue ETL Jobs | None provisioned | \$0.00 | \$0.00000 |
| **TOTAL ESTIMATED RUN COST** | — | — | — | **< \$0.001 (0.1¢)** |

- **Unexpected Charge Prevention:** Zero billable cloud compute instances (no EC2, no EMR, no Glue Jobs, no Lambda). 1.0 GB Athena query scan cutoff strictly enforced.

---

## 9. Security Assessment

1. **Zero Static Credentials:** `gh secret list` confirms zero AWS access keys (`AKIA...`) stored in GitHub secrets.
2. **Immutable OIDC Scoping:** Trust relationship is strictly pinned to:
   `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main`
   Forks, pull requests, and feature branches are strictly denied.
3. **Transport Security:** S3 bucket policy enforces TLS-only (`DenyInsecureTransport`).
4. **Data Isolation:** S3 bucket has 100% public access blocks enabled; encryption is enforced with `AES256`.
5. **JobCare AI Isolation:** Confirmed zero interaction or overlap with JobCare AI or other AWS accounts.

---

## 10. Local Validation Suite Results

All verification suites executed locally and verified:

| Test Suite | Scope | Result | Details |
| :--- | :--- | :--- | :--- |
| **Pytest Unit Regression** | Adapters, CLI, Iceberg, Normalization, Orchestrator | **92 Passed** (0 Failed) | 6.82s execution time |
| **SQL Static Validation** | 16 Analytical Queries on DuckDB | **16 Passed** (0 Failed) | Parity engine verified |
| **Terraform Format** | `infrastructure/terraform/` | **Clean** (`fmt -check`) | Compliant with HCL standards |
| **Terraform Validation** | Providers, Resources & Variables | **Valid** (`validate`) | Syntax verified |
| **Terraform Plan** | Drift & Change Check | **0 to add, 0 to change, 0 to destroy** | Infrastructure matches state |
| **Secret Scanning** | Git History & Working Tree | **0 Secrets Found** | Checked via `scan_secrets.py` |
| **Workflow YAML Validation** | Staged GitHub Actions Workflows | **Valid** | Parsed via YAML parser |

---

## 11. Outstanding Blockers

- **None.** All code, permissions, workflows, and validation gates are complete and compliant.

---

## 12. Exact Proposed Execution Commands (Stage 5.2)

To execute the first controlled live run (after receiving explicit user approval):

```bash
# Execute controlled live ingestion: 1 source (arbeitnow), maximum 20 records
gh workflow run manual_controlled_ingestion.yml \
  --ref main \
  -f confirm_live_execution=true \
  -f dry_run=false \
  -f source=arbeitnow \
  -f max_records=20
```

To monitor execution:
```bash
gh run list --workflow=manual_controlled_ingestion.yml --limit 3
gh run view <RUN_ID> --log
```

---

## 13. GO / NO-GO Recommendation

| Target Activity | Recommendation | Justification |
| :--- | :--- | :--- |
| **Controlled 20-Record Live Run (Stage 5.2)** | **GO** | All permissions, dual safety gates, bounded limits, Iceberg snapshot isolation, and rollbacks are verified. |
| **Unattended Automated Scheduled Runs** | **NO-GO** | Keep `.github/workflows/scheduled_pipeline.yml` in dry-run mode until Stage 5.2 live execution is verified. |

