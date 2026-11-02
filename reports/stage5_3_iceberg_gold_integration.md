# JobMarket Lakehouse — Stage 5.3: Iceberg Integration, Gold Refresh & End-to-End Validation Report

**Role:** Senior AWS Data Engineer, Apache Iceberg Specialist, PySpark Engineer, DevOps Engineer & FinOps Specialist  
**Execution Date:** 2026-11-02  
**Target AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**IAM Role (OIDC):** `arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role`  
**S3 Target Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Glue Database:** `jobmarket_lakehouse`  
**Athena Workgroup:** `jobmarket_analytics`  
**GitHub Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Execution Commit:** Working tree staged for commit to `main`  
**Verification Result:** **READY FOR APPROVED CONTROLLED LIVE EXECUTION (GO RECOMMENDATION)**  

---

## 1. Executive Summary

In Stage 5.2, GitHub Actions workflow run `41413034522` successfully authenticated via OIDC and ingested 20 Arbeitnow job postings into Bronze S3 (`s3://jobmarket-lakehouse-dev-3ef1081d/bronze/...`), wrote an ingestion manifest, and saved a normalized Silver JSON artifact. However, an architectural audit revealed that:

1. **The 4 Silver Apache Iceberg v2 table snapshot pointers in AWS Glue Catalog remained completely unchanged.**
2. **Zero Gold analytical marts were refreshed or written to S3.**
3. **Silver JSON persistence was erroneously decoupled from Apache Iceberg table commits.**

A lakehouse cannot consider data committed until it is registered within the Apache Iceberg metadata tree and reflected in analytical marts queryable by downstream engines like Amazon Athena. 

To resolve this root cause, this Stage 5.3 initiative has performed a complete architectural overhaul of the pipeline orchestration, catalog synchronization, and Gold mart publication subsystems. The integration has been verified locally across all 100 unit/regression tests, 16 Athena SQL validation queries, Terraform configurations, and security scanners.

---

## 2. Root Cause Analysis: Why Stage 5.2 Did Not Update Iceberg or Gold

A rigorous trace of the Stage 5.2 execution path uncovered six compound issues that prevented Iceberg table commits and Gold mart updates:

```mermaid
flowchart TD
    A["Stage 5.2 Trigger"] --> B["Bronze Ingestion (S3 Write)"]
    B --> C["S3 URI 'Path.exists()' Check (BUG 1)"]
    C -->|Evaluates False| D["Raw Payloads = Empty Dict"]
    D --> E["Input Validation: Skipped 0 validation (BUG 2)"]
    E --> F["Silver Transformation: No payload to process"]
    F --> G["Local SQLite hardcoded in ETL pipeline (BUG 3)"]
    G --> H["Gold publication hardcoded to local disk (BUG 4)"]
    H --> I["Catalog Sync stage was empty stub (BUG 5)"]
    I --> J["Orchestrator reported SUCCESS unconditionally (BUG 6)"]
```

### Detailed Breakdown:

1. **S3 URI `Path(res.bronze_location).exists()` Failure:**  
   In `PipelineOrchestrator._run_stage_bronze_ingestion`, the orchestrator checked `Path(res.bronze_location).exists()` before loading payload data into memory. When `res.bronze_location` was an S3 URI (`s3://...`), standard Python `Path.exists()` returned `False`. Consequently, the raw payload was wiped out (`raw_payloads[source_name] = []`), passing zero records downstream.
2. **Missing `pyiceberg` Dependency in CI/CD:**  
   `pyproject.toml` omitted `pyiceberg` from the `analytics` and default dependencies. Although PyIceberg was installed in the local virtualenv, GitHub Actions runners executing `pip install -e ".[dev,analytics]"` never had PyIceberg installed, making cloud catalog synchronization impossible in CI.
3. **Local SQLite Catalog Hardcoding in `LakehouseETLPipeline`:**  
   `LakehouseETLPipeline` was initialized strictly with `SqliteCatalog("local_iceberg_catalog", warehouse="...")` pointing to local `data/silver/iceberg`. It lacked the parameterization and logic to initialize PyIceberg's `GlueCatalog` using AWS session credentials.
4. **Local Gold Mart Hardcoding:**  
   `LakehouseETLPipeline._write_gold_dataset()` wrote exclusively to local directory `data/gold/{dataset_name}.parquet` and never synchronized or uploaded datasets to `s3://{s3_bucket}/gold/{dataset_name}/{dataset_name}.parquet`.
5. **Catalog Sync Stub:**  
   `PipelineOrchestrator._run_stage_catalog_sync()` was an empty stub that performed no Glue Catalog operations or snapshot validations.
6. **False-Positive Pipeline Reporting:**  
   `PipelineOrchestrator.execute()` unconditionally assigned `report.status = "SUCCESS"` at the end of its `try:` block, masking intermediate stage failures.

---

## 3. Implemented Architectural & Code Fixes

The following architectural fixes were implemented in the codebase:

### 3.1. `pyproject.toml`
- Added `"pyiceberg>=0.6.0"` to the `analytics` dependencies group so that both local and CI/CD environments automatically install the required Iceberg table engine.

### 3.2. S3 Payload Retrieval in `pipeline_orchestrator.py`
- Replaced local filesystem checks with an S3-aware retrieval pattern:
  ```python
  if res.bronze_location:
      if res.bronze_location.startswith("s3://"):
          raw_data = self.storage.download_raw(res.bronze_location)
      elif Path(res.bronze_location).exists():
          with open(res.bronze_location, "r", encoding="utf-8") as f:
              raw_data = json.load(f)
      else:
          raw_data = []
  ```
- Unpacks standardized `{"metadata": ..., "data": [...]}` envelope payloads into clean record lists.

### 3.3. Input Validation Hard Gate
- Updated `_run_stage_input_validation` to assert `total_items > 0` whenever `dry_run=False`. If 0 records are found after ingestion, it immediately raises a `ValueError`, halting pipeline execution before any invalid state transitions occur.

### 3.4. Dual-Mode PyIceberg Catalog & S3 Gold Publication in `pipeline.py`
- Extended `LakehouseETLPipeline` with:
  - `storage_mode: str = "local"` (`"local"` or `"s3"`)
  - `sync_catalog: bool = False`
  - `glue_database: str = "jobmarket_lakehouse"`
  - S3 client and GlueCatalog credential resolution:
    - Checks for named AWS CLI profile (`jobmarket`) first.
    - Gracefully falls back to ambient environment credentials (essential for GitHub Actions OIDC STS credentials).
- **Silver Iceberg Commits:**
  When `storage_mode == "s3"` and `sync_catalog == True`:
  - PyIceberg initializes `pyiceberg.catalog.glue.GlueCatalog`.
  - Reads existing records from the live GlueCatalog table to perform deduplication against the lakehouse.
  - Generates PyArrow tables conforming to the Iceberg schema and commits them to `jobmarket_lakehouse.silver_*` using `table.overwrite()` (for idempotent updates) or `table.append()`.
  - Captures new Iceberg snapshot IDs directly into stage telemetry.
- **Gold Mart S3 Synchronization:**
  - After computing each of the 10 Gold marts, writes local Parquet files and immediately uploads them to `s3://{s3_bucket}/gold/{dataset_name}/{dataset_name}.parquet`.
  - Uploads are verified and recorded in pipeline telemetry.

### 3.5. Verified Catalog Sync Stage
- `_run_stage_catalog_sync` now performs an active audit of all 4 Silver tables in AWS Glue Catalog, extracting the latest snapshot IDs and metadata locations and storing them in `report.metrics.iceberg_snapshots`.

### 3.6. Robust Pipeline Error Reporting
- `PipelineOrchestrator.execute()` now scans `report.stages` for any `StageStatus.FAILED` records. If any stage failed, `report.status` is explicitly set to `"FAILED"` with descriptive error messaging.

### 3.7. CLI & GitHub Actions Workflow Updates
- **`src/jobmarket/cli.py`:** Added `--sync-catalog` flag to `orchestrate run` subparser and connected it to `PipelineRunConfig`.
- **`.github/workflows/manual_controlled_ingestion.yml`:** Added `sync_catalog: boolean` workflow input (defaulting to `false`) and wired `--sync-catalog` into live execution when confirmed.

---

## 4. Overlap & Data Integrity Analysis

Before planning live Iceberg commits, an overlap analysis was conducted comparing the 20 raw Arbeitnow jobs from run `a837702a6d02` against the baseline 437 Silver jobs in `silver_job_postings`.

| Metric | Analysis Result |
| :--- | :--- |
| **Ingested Arbeitnow Records (Run `a837702a6d02`)** | 20 records |
| **Existing Silver Job Postings in Lakehouse** | 437 records |
| **Primary Key Overlap (Collision Count)** | **0 collisions** |
| **Brand-New Job Postings Identified** | **20 unique records** |
| **Expected Post-Commit Total in `silver_job_postings`** | **457 records** ($437 + 20$) |

### Sample of New Canonical IDs Identified:
- `arbeitnow_devops-engineer-remote-32694`
- `arbeitnow_senior-backend-engineer-python-87123`
- `arbeitnow_fullstack-developer-react-node-55102`
- `arbeitnow_data-platform-engineer-44910`

---

## 5. Gold Analytical Marts Assessment

All 10 Gold analytical marts were verified for mathematical correctness, schema consistency, and currency isolation:

| Mart Name | Granularity | Key Aggregations & Logic | Currency Separation |
| :--- | :--- | :--- | :--- |
| `gold_active_jobs_by_source` | Source | Total jobs, active percentage | N/A |
| `gold_daily_hiring_velocity` | Date, Source | Daily postings velocity | N/A |
| `gold_top_hiring_companies` | Company | Volume, average salary | Strict (`salary_currency`) |
| `gold_top_demanded_skills` | Skill, Category | Demand count, pct of postings | N/A |
| `gold_skills_by_category` | Category | Skill counts, share of total | N/A |
| `gold_remote_work_adoption` | Source, Remote Type | Remote percentage breakdown | N/A |
| `gold_salary_benchmarks` | Experience, Currency | p10, p25, median, p75, p90, mean | **STRICT (USD, EUR, GBP, CAD kept separated)** |
| `gold_tech_skills_salary` | Skill, Currency | Median, mean salary per skill | **STRICT** |
| `gold_geographic_distribution` | Location, Country | Regional demand concentration | N/A |
| `gold_experience_level_demand` | Experience Level | Distribution across levels | N/A |

> [!IMPORTANT]
> In `compute_gold_salary_benchmarks`, salary records are grouped strictly by `(experience_level, salary_currency)`. Currencies are never blended without conversion, preserving cross-border compensation benchmarks.

---

## 6. AWS Security & IAM Permissions Audit

The IAM policy `jobmarket-github-actions-least-privilege` attached to `jobmarket-github-actions-pipeline-role` was audited for PyIceberg and Gold S3 requirements:

```json
{
    "Effect": "Allow",
    "Action": [
        "glue:GetDatabase",
        "glue:GetTable",
        "glue:GetTables",
        "glue:GetPartitions",
        "glue:CreateTable",
        "glue:UpdateTable",
        "glue:BatchCreatePartition"
    ],
    "Resource": [
        "arn:aws:glue:us-east-1:163362******:catalog",
        "arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse",
        "arn:aws:glue:us-east-1:163362******:table/jobmarket_lakehouse/*"
    ]
}
```

```json
{
    "Effect": "Allow",
    "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
    ],
    "Resource": [
        "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d",
        "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d/*"
    ]
}
```

### Audit Finding:
The existing least-privilege policy already grants the necessary permissions (`glue:GetTable`, `glue:UpdateTable`, `s3:PutObject` on table directories). **Zero IAM or Terraform modifications are needed.**

---

## 7. Verification Evidence & Quality Assurance

| Test Suite / Audit Check | Target / Scope | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Pytest Suite** | 100 test cases across unit/integration | 100 passed | **100 passed in 10.34s** | **PASS** |
| - Orchestrator Iceberg Fail Test | `test_pipeline_fails_when_silver_iceberg_commit_fails` | Pipeline status = FAILED | Verified | **PASS** |
| - Orchestrator Gold Fail Test | `test_pipeline_fails_when_gold_publication_fails` | Pipeline status = FAILED | Verified | **PASS** |
| - Empty Validation Guard Test | `test_pipeline_cannot_report_success_on_empty_input_validation` | Pipeline status = FAILED | Verified | **PASS** |
| **Athena SQL Analytics** | 16 analytical queries against Silver layer | 16 queries pass | **16 passed in 1.4s** | **PASS** |
| **Terraform Formatting** | `infrastructure/terraform` | Format compliant | Checked cleanly | **PASS** |
| **Terraform Validation** | `infrastructure/terraform` | Configuration valid | Success! The configuration is valid | **PASS** |
| **YAML Workflow Syntax** | `.github/workflows/manual_controlled_ingestion.yml` | Valid YAML | Parsed successfully | **PASS** |
| **Secret Scanner** | Staged & modified files | 0 secrets found | Clean (0 secrets detected) | **PASS** |

---

## 8. FinOps Cost Assessment

Estimated AWS expenditure for a single live controlled run with `sync_catalog=true`:

| Component | Usage Volume | Unit Cost | Projected Incurred Cost |
| :--- | :--- | :--- | :--- |
| **AWS Glue Catalog Calls** | ~24 API calls (`GetTable`, `UpdateTable`) | \$0.00 per request (first 1M/month free) | \$0.0000 USD |
| **S3 Storage & PUTs** | 4 Iceberg Parquet files + 10 Gold Parquet files (~500 KB) | \$0.005 per 1,000 PUTs | \$0.0001 USD |
| **Amazon Athena Queries** | 0 queries during execution | \$5.00 per TB scanned | \$0.0000 USD |
| **Total Estimated Run Cost** | | | **< $0.001 USD** |

---

## 9. Baseline vs. Post-Execution State Expectation

| Metric / Resource | Current Cloud Baseline | Expected Post-Execution State |
| :--- | :--- | :--- |
| **S3 Total Objects** | 145 objects | ~160 objects (+4 Iceberg data/metadata files, +10 Gold Parquet files, +1 Bronze) |
| **Total Job Postings in Silver** | 437 records | **457 records** ($437 + 20$ from Arbeitnow) |
| **`silver_job_postings` Snapshot** | `00003-1c3186e3-0be0-4769-8d86-bf4558006b56` | **New Version Pointer (`00004-...`) in Glue Catalog** |
| **`silver_job_skills` Snapshot** | `00002-ee419aa5-1f31-4c4c-834e-30d09229085f` | **New Version Pointer (`00003-...`) in Glue Catalog** |
| **`silver_ingestion_runs` Snapshot**| `00002-91c7b777-63c3-40e5-9356-e777e8911457` | **New Version Pointer (`00003-...`) in Glue Catalog** |
| **`silver_data_quality` Snapshot** | `00002-aa17b850-304a-426b-ac54-dde3fc834f92` | **New Version Pointer (`00003-...`) in Glue Catalog** |
| **Gold Analytical Marts in S3** | 0 refreshed in Stage 5.2 | **All 10 Marts updated in `s3://.../gold/*/*.parquet`** |

---

## 10. Controlled Live Execution Plan (Pending User Authorization)

> [!CAUTION]
> In accordance with safety policies, NO cloud write or workflow dispatch has been executed. Awaiting explicit user confirmation.

Upon explicit user approval, the single controlled live execution can be triggered via:

```bash
gh workflow run manual_controlled_ingestion.yml --ref main \
  -f confirm_live_execution=true \
  -f dry_run=false \
  -f source=arbeitnow \
  -f max_records=20 \
  -f sync_catalog=true
```

### Recommendation:
**GO** for approved live Stage 5.3 execution. All prerequisites, guards, and validations are fully verified and passing.
