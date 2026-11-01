# JobMarket Lakehouse — Stage 3 Pre-Deployment Readiness Report

**Date:** November 1, 2026  
**AWS Profile:** `jobmarket`  
**AWS Region:** `us-east-1`  
**Target S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Target Glue Database:** `jobmarket_lakehouse`  
**Target Athena Workgroup:** `jobmarket_analytics`  
**Caller Identity:** `arn:aws:iam::***:user/jobmarket-dev` (masked for security)

---

## 1. Executive Summary

This readiness audit validates all architectural, data integrity, FinOps, and security requirements prior to executing `terraform apply` for Stage 3. All 7 pre-deployment verification checks have **PASSED**.

---

## 2. Detailed Verification Checklist

### Check 1: Genuine Apache Iceberg Tables Verification
All 4 Silver layer tables are genuine Apache Iceberg format-version 2 tables with full metadata, snapshots, and Avro manifests generated and validated via the PyIceberg catalog:

| Iceberg Table | Format Version | Snapshot ID | Operation | Manifest List File (.avro) | Scan Row Count | Columns |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: |
| `silver_job_postings` | 2 | `2810971417630798649` | `Operation.APPEND` | `snap-2810971417630798649-0-3da6bd19...avro` | 437 | 23 |
| `silver_job_skills` | 2 | `8443455268866378633` | `Operation.APPEND` | `snap-8443455268866378633-0-fe117f15...avro` | 1,302 | 6 |
| `silver_ingestion_runs` | 2 | `1097686572207046465` | `Operation.APPEND` | `snap-1097686572207046465-0-1fd643f1...avro` | 8 | 10 |
| `silver_data_quality` | 2 | `6769989941833328801` | `Operation.APPEND` | `snap-6769989941833328801-0-5a10c7c0...avro` | 8 | 10 |

- **Catalog Read/Write Support:** PyIceberg and PyArrow verify ACID snapshot reads and schema conformity. PySpark ACID `MERGE INTO` DDLs configured in `src/jobmarket/spark/iceberg_manager.py`.

---

### Check 2: S3 Upload & Glue Catalog Registration Process
- **Deployment Process Script:** `scripts/deploy_stage3_catalog.py` implemented and verified in dry-run mode.
- **Silver Iceberg Synchronization:** Uploads 8 files (compressed Parquet data and canonical `v1.metadata.json` updated with canonical S3 URIs).
- **Gold Analytical Marts Synchronization:** Uploads 20 files (10 Parquet + 10 JSON datasets) to partitioned prefixes under `s3://jobmarket-lakehouse-dev-3ef1081d/gold/<table_name>/`.
- **Glue Registration:** Registers all 4 Iceberg tables (`classification: iceberg`, `org.apache.iceberg.mr.hive.HiveIcebergSerDe`, `metadata_location`) and all 10 Gold marts in `jobmarket_lakehouse`.

---

### Check 3: Athena Engine 3 SQL Compatibility
- All 16 SQL queries in `infrastructure/sql/athena/` use native Presto/Trino syntax compatible with Athena Engine 3:
  - Percentiles: `APPROX_PERCENTILE(salary_max, 0.50)`
  - String manipulation: `ARRAY_JOIN(arr, ', ')`
  - Temporal filtering: `DATE_TRUNC('day', posted_at)`, `TIMESTAMP '...'`
  - Partition pruning: `source = 'greenhouse' AND posted_at >= TIMESTAMP '...'`
  - Database qualification: explicitly qualified as `jobmarket_lakehouse.<table_name>`.
- **Validation:** 16 out of 16 queries passed semantic and analytical execution in `scripts/test_athena_queries.py`.

---

### Check 4: Athena Scan Limit & FinOps Guardrails
- **Configured Limit:** Reduced from 10 GB to **1 GB (`1,073,741,824` bytes)** in `infrastructure/terraform/glue_athena.tf`.
- **FinOps Impact:** Caps maximum scan cost per runaway query at **$0.005** (half a cent), protecting against unexpected Athena query spikes on dev workloads.
- **Enforcement:** `enforce_workgroup_configuration = true` prevents client queries from overriding this limit.

---

### Check 5: Least-Privilege IAM Policies Verification
- **Role:** `jobmarket-glue-lakehouse-role`
  - **Trust Policy:** Strictly limited to service principal `glue.amazonaws.com`.
  - **Permissions Policy (`jobmarket-glue-least-privilege`):**
    - S3: `arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d` and `arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d/*` (Read/Write).
    - Glue Catalog: `arn:aws:glue:us-east-1:*:database/jobmarket_lakehouse` and `table/jobmarket_lakehouse/*`.
    - CloudWatch Logs: `arn:aws:logs:us-east-1:*:log-group:/aws-glue/jobs/*`.
  - Zero broad wildcards (`*`) on S3 or external resources. No JobCare AI access.

---

### Check 6: Terraform State & Resource Plan
- **Terraform Plan Results:**
  - **5 to add, 0 to change, 0 to destroy.**
  - **Existing S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d` is 100% untouched.
  - **Resources to Add:**
    1. `aws_glue_catalog_database.jobmarket_lakehouse`
    2. `aws_athena_workgroup.jobmarket` (`jobmarket_analytics`)
    3. `aws_iam_role.glue_job_role` (`jobmarket-glue-lakehouse-role`)
    4. `aws_iam_policy.glue_lakehouse_policy` (`jobmarket-glue-least-privilege`)
    5. `aws_iam_role_policy_attachment.glue_lakehouse_attach`

---

### Check 7: Zero Automated Billable Compute
- **Glue Spark Jobs:** None provisioned or scheduled (`0 aws_glue_job`).
- **Glue Crawlers:** None provisioned (`0 aws_glue_crawler`), saving ~$108/month in scheduled DPU charges.
- **EventBridge/Lambda:** 0 automated compute triggers.
- **Estimated Idle Cost:** **$0.00 / month**.

---

## 3. Test Suite Baseline
- **Python 3.11 (`.venv_spark`):** 76 passed in 16.33s.
- **Python 3.14 (main):** 76 passed in 11.72s.
- **Athena SQL Validation:** 16 passed, 0 failed in `scripts/test_athena_queries.py`.

