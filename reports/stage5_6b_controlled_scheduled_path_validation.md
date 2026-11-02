# JobMarket Lakehouse — Stage 5.6B: Authorized Controlled Live Scheduled-Path Test, Cloud Reconciliation & Automatic Disarming Report

**Execution Timestamp:** 2026-11-02T16:48:00+05:30  
**Repository:** `taksh1507/jobmarket-lakehouse-starter`  
**Branch:** `main`  
**Execution Commit SHA:** `805ed8081ef91ca2e7dba92b3d49f269cad5a1a0` (`805ed80`)  
**GitHub Actions Run ID:** `41435631804`  
**GitHub Actions Run URL:** [https://github.com/taksh1507/jobmarket-lakehouse-starter/actions/runs/41435631804](https://github.com/taksh1507/jobmarket-lakehouse-starter/actions/runs/41435631804)  
**Workflow:** `.github/workflows/scheduled_pipeline.yml`  
**Trigger Classification:** `SCHEDULED_PATH_MANUAL_TRIGGER` (`workflow_dispatch`)  
**AWS Account ID:** `163362******` (Masked for Security)  
**AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**Primary S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Glue Database:** `jobmarket_lakehouse`  
**Athena Workgroup:** `jobmarket_analytics`  
**GitHub Actions OIDC IAM Role:** `jobmarket-github-actions-pipeline-role`  
**Final Scheduling Gate State:** **DISABLED (FAIL-CLOSED)**  
**Overall Validation Result:** **PASS — SCHEDULED-PATH LIVE EXECUTION, ATOMIC ICEBERG COMMITS, GOLD MANIFEST PUBLICATION & DISARMING FULLY VERIFIED**

---

## A. Executive Summary

Stage 5.6B successfully executed the user-authorized single live verification of the JobMarket Lakehouse scheduled execution path (`.github/workflows/scheduled_pipeline.yml`). 

This test validated that the automated pipeline logic—hardened in Stage 5.6A with fail-closed safety guards, structured operational telemetry, and atomic Gold generation tracking—executes seamlessly in an ephemeral GitHub Actions cloud runner when authorized. 

Following execution, the live activation secret `SCHEDULED_LIVE_AUTHORIZED` was **immediately deleted**, returning the repository to its permanent fail-closed safe state where all unattended cron executions default to `DRY-RUN` simulation mode.

### Key Operational Results:
1. **Scheduled-Path Workflow Verification:** Dispatched `.github/workflows/scheduled_pipeline.yml` via `workflow_dispatch` with dual authorization (`SCHEDULED_LIVE_AUTHORIZED=true` and `dry_run=false`). The runner verified git revision `805ed80`, assumed AWS IAM role `jobmarket-github-actions-pipeline-role` via keyless OIDC, and executed the orchestrator in `LIVE` mode.
2. **Bronze Ingestion & Manifesting:** Fetched 20 raw jobs from Arbeitnow, persisted the Bronze JSON payload (`85,704 bytes`), and generated an immutable ingestion manifest (`run_id=a26074ff3e24`) with SHA-256 payload checksum verification.
3. **Primary Key Reconciliation & Deduplication:** Out of 20 fetched jobs, 13 were identified as previously ingested and left unchanged, while 7 were identified as novel job postings. The pipeline reconciled primary keys with zero duplicate canonical IDs ($457 + 7 = 464$ total unique job postings).
4. **Apache Iceberg v2 Atomic Commits:** All 4 Silver Iceberg tables committed new snapshot metadata with OCC validation in AWS Glue Catalog.
5. **Atomic Gold Generation Publication:** Successfully generated and published `gold/latest_generation.json` (Generation `gold_gen_1793618335_dc024a`) along with updated Parquet datasets across all 10 Gold analytical marts.
6. **Mandatory Disarming:** Deleted repository secret `SCHEDULED_LIVE_AUTHORIZED` immediately upon run completion; confirmed gate is disabled.

---

## B. Preflight & Environmental Safety Audit

Before executing any write or modifying repository secrets, all mandatory preflight checks were completed with read-only inspection:

| Preflight Check | Requirement | Verified Observation | Status |
|---|---|---|:---:|
| **Git Revision** | Must match Stage 5.6A commit `805ed80` | Local HEAD and `origin/main` at `805ed8081ef9...`; working tree clean | **PASS** |
| **Workflow Code** | Inspect `scheduled_pipeline.yml` | Fail-closed gate requires exact string `"true"`; bounds `--max-records 20` | **PASS** |
| **Trigger Type** | Classified precisely | `SCHEDULED_PATH_MANUAL_TRIGGER` via `workflow_dispatch` | **PASS** |
| **Concurrency Lock** | Mutual exclusion active | Both workflows share `group: jobmarket-lakehouse-pipeline` (`cancel-in-progress: false`) | **PASS** |
| **Active Runs** | Zero competing workflows | `gh run list` confirmed 0 active or pending runs | **PASS** |
| **Cron Isolation** | No cron overlap during test | Scheduled cron (`0 6 * * *` UTC) >18 hours away; cron cannot execute live | **PASS** |
| **Activation Gate** | Must be disabled before test | `gh secret list` confirmed only `AWS_ROLE_ARN` present; gate unset | **PASS** |
| **AWS Baseline** | Document existing cloud state | S3: 233 objects (12.38 MB); Glue: 14 tables; Silver postings: 457 | **PASS** |
| **Source Scope** | Restricted strictly to Arbeitnow | Single source `arbeitnow` specified; max 20 records bounded | **PASS** |
| **Athena Costs** | Zero paid Athena queries | Verified with read-only boto3, S3 API, and local PyArrow/DuckDB | **PASS** |
| **Preflight Verdict** | Explicit Go/No-Go Decision | All 10 preflight checkpoints passed | **GO** |

### Clarification on Source Inventory (18 Adapters vs. 8 Active Sources)
As reconciled during preflight:
- The repository defines **18 provider adapter modules** in `src/jobmarket/adapters/` (including Adzuna, BambooHR, Jooble, Personio, USAJobs, Workday, etc.).
- Of these, **8 adapters** (Arbeitnow, Ashby, Breezy, Greenhouse, Himalayas, Lever, Remotive, SmartRecruiters) represent public/open endpoints operational without private corporate API keys or enterprise subscriptions.
- For Stage 5.6B, **Arbeitnow** was strictly enforced as the sole active ingestion source.

---

## C. Execution Timeline

| Event Timestamp (UTC) | Local Time (IST) | Component | Action / Observation |
|---|---|---|---|
| `11:17:14Z` | 16:47:14 | GitHub CLI | Temporarily armed secret `SCHEDULED_LIVE_AUTHORIZED=true`. |
| `11:17:28Z` | 16:47:28 | GitHub Actions | Dispatched workflow `scheduled_pipeline.yml` (Run ID: `41435631804`). |
| `11:18:01Z` | 16:48:01 | Runner VM | Ephemeral Ubuntu 24.04 runner initialized; checked out revision `805ed80`. |
| `11:18:30Z` | 16:48:30 | Safety Guard | Evaluated fail-closed gate: `[APPROVED] Scheduled live execution authorized`. |
| `11:18:31Z` | 16:48:31 | AWS OIDC | Assumed role `jobmarket-github-actions-pipeline-role` via OIDC. |
| `11:18:32Z` | 16:48:32 | Orchestrator | Initiated live ingestion run `run_1793618312_634cac` for `arbeitnow`. |
| `11:18:33Z` | 16:48:33 | S3 Storage | Ingested 20 raw jobs; uploaded Bronze payload & manifest (`a26074ff3e24`). |
| `11:18:52Z` | 16:48:52 | PyIceberg | Reconciled primary keys; committed snapshots for 4 Silver Iceberg tables. |
| `11:18:55Z` | 16:48:55 | Data Quality | Great Expectations validation passed with score **100.0%**. |
| `11:18:56Z` | 16:48:56 | Gold Engine | Published 10 Gold marts and uploaded manifest `gold/latest_generation.json`. |
| `11:18:58Z` | 16:48:58 | Glue Catalog | Synchronized AWS Glue Data Catalog table metadata. Run completed (26.27s). |
| `11:19:00Z` | 16:49:00 | Workflow Exit | Artifacts uploaded (`scheduled-run-reports.zip`); job exited `SUCCESS`. |
| `11:19:15Z` | 16:49:15 | GitHub CLI | **DISARMED:** Executed `gh secret delete SCHEDULED_LIVE_AUTHORIZED`. |
| `11:19:20Z` | 16:49:20 | Security Audit | Confirmed `SCHEDULED_LIVE_AUTHORIZED` secret is completely removed. |

---

## D. Bronze Ingestion Reconciliation

The Bronze layer captured the raw HTTP payload and generated an immutable ingestion manifest:

| Metric | Recorded Value | Verification Evidence |
|---|---|---|
| **Pipeline Run ID** | `run_1793618312_634cac` | Orchestrator execution run identifier |
| **Bronze Ingestion Run ID**| `a26074ff3e24` | Ingestion engine batch identifier |
| **Source Provider** | `arbeitnow` | Single authorized source |
| **Raw Records Fetched** | 20 | Hard bounded limit strictly enforced |
| **Records Accepted** | 20 | 100% valid JSON objects parsed |
| **Records Rejected** | 0 | Zero malformed or unparseable payloads |
| **HTTP Status Code** | 200 | Verified via `manifest.json` |
| **Payload Size** | 85,704 bytes | S3 Object size |
| **Payload S3 URI** | `s3://jobmarket-lakehouse-dev-3ef1081d/bronze/source=arbeitnow/year=2026/month=11/day=02/run_id=a26074ff3e24/payload.json` | Verified in S3 inventory |
| **Manifest S3 URI** | `s3://jobmarket-lakehouse-dev-3ef1081d/manifests/source=arbeitnow/year=2026/month=11/day=02/run_id=a26074ff3e24/manifest.json` | Verified in S3 inventory |
| **Payload SHA-256 Checksum** | `03ffb02fd1f15827f3ac1809c13e0b7de66c98df4ab39bd693443772144817d2` | Matches uploaded payload bytes |

---

## E. Silver Iceberg Table Reconciliation

All 4 Apache Iceberg tables advanced their snapshot metadata version in AWS Glue and S3, maintaining complete ACID transaction history:

| Dataset / Table Name | Baseline (Pre-Run) | Observed (Post-Run) | Delta | Committed Snapshot ID | Metadata Version | Integrity Result |
|---|---:|---:|---:|---|---|:---:|
| **`silver_job_postings`** | 457 | **464** | **+7** | `4348309136763491341` | `00006-16b7dcda...` | **PASS (0 Duplicates)** |
| **`silver_job_skills`** | 1,357 | **1,367** | **+10** | `4254602319566968321` | `00005-5eece3ac...` | **PASS (100% Mapped)** |
| **`silver_ingestion_runs`** | 2 | **3** | **+1** | `1677752563354183094` | `00005-83bdf654...` | **PASS (History Preserved)** |
| **`silver_data_quality`** | 2 | **3** | **+1** | `888153267290810621` | `00005-7810a5e5...` | **PASS (History Preserved)** |

### Granular Primary Key Deduplication Analysis:
Reading the raw committed Parquet file (`00000-0-abc131d8-b8aa-4a82-8a6e-276830b4971a.parquet`, 795,449 bytes) via PyArrow confirmed:
- **Total rows in table:** **464**
- **Unique `canonical_job_id` values:** **464**
- **Duplicate IDs:** **0** (100.0% unique primary keys)
- **Batch Breakdown:**
  - `inserted_records_count`: **7** (new postings)
  - `unchanged_records_count`: **13** (overlapping postings recognized from previous runs)
  - `updated_records_count`: **0**
- **No-Deletion Policy Verification:**
  $$\text{Post-Count} = \text{Pre-Count} + \text{Inserted-Count} \implies 457 + 7 = \mathbf{464}$$
- **Postings by Source:**
  - `arbeitnow`: **327** ($320 + 7$)
  - `ashby`: **74** (Unchanged)
  - `greenhouse`: **19** (Unchanged)
  - `himalayas`: **19** (Unchanged)
  - `remotive`: **12** (Unchanged)
  - `lever`: **10** (Unchanged)
  - `smartrecruiters`: **2** (Unchanged)
  - `breezy`: **1** (Unchanged)
  - **Sum across all sources:** **464**

---

## F. Gold Analytical Marts & Generation Manifest Verification

All 10 Gold analytical marts were refreshed over the updated Silver dataset (464 postings) and published to S3 along with the atomic generation manifest:

| Mart Name | Rows | Size (Bytes) | S3 ETag | Last Modified (UTC) | Reconciliation Status |
|---|---:|---:|---|---|:---:|
| `gold_daily_hiring_trends` | 62 | 2,345 | `"02c478152387406cfb9d479c11e98d47"` | 2026-11-02 11:18:56 | **PASS** |
| `gold_company_hiring_volume` | 217 | 4,959 | `"73e9faf14cc226261c19e41ca6b46057"` | 2026-11-02 11:18:56 | **PASS (+4 companies)** |
| `gold_source_posting_distribution`| 8 | 1,330 | `"00fbea6b9e184f1444d44d07d76aeaf3"` | 2026-11-02 11:18:56 | **PASS (Total: 464)** |
| `gold_remote_vs_onsite` | 2 | 1,187 | `"cd3bce230773a73c14fcf70dd3ca7265"` | 2026-11-02 11:18:56 | **PASS** |
| `gold_skill_demand` | 363 | 6,897 | `"b9acaf19e60c5dfedecd40e98e599c01"` | 2026-11-02 11:18:56 | **PASS (+3 skills)** |
| `gold_location_distribution` | 25 | 1,657 | `"3ae109ff814c0e8622df039b3dab7f62"` | 2026-11-02 11:18:56 | **PASS** |
| `gold_seniority_distribution` | 6 | 1,265 | `"af7d508c0fc6f82e42f60995b442b09a"` | 2026-11-02 11:18:56 | **PASS** |
| `gold_salary_benchmarks` | 6 | 2,271 | `"73e3ebbb442ebd095cbe416fa662a91f"` | 2026-11-02 11:18:56 | **PASS (Currencies isolated)** |
| `gold_source_reliability` | 1 | 2,170 | `"3eeae069617afd10bb4513eb5f88b44b"` | 2026-11-02 11:18:56 | **PASS** |
| `gold_data_quality_trends` | 3 | 2,351 | `"36920a69e672a2ddda2d595cc619d5b9"` | 2026-11-02 11:18:56 | **PASS (+1 evaluation)** |

### Gold Generation Manifest (`gold/latest_generation.json`):
```json
{
  "generation_id": "gold_gen_1793618335_dc024a",
  "created_at": "2026-11-02T11:18:55.070136+00:00",
  "status": "COMMITTED",
  "datasets_count": 10,
  "datasets": {
    "gold_daily_hiring_trends": { "records_count": 62, "file_size_bytes": 2345 },
    "gold_company_hiring_volume": { "records_count": 217, "file_size_bytes": 4959 },
    "gold_source_posting_distribution": { "records_count": 8, "file_size_bytes": 1330 },
    "gold_remote_vs_onsite": { "records_count": 2, "file_size_bytes": 1187 },
    "gold_skill_demand": { "records_count": 363, "file_size_bytes": 6897 },
    "gold_location_distribution": { "records_count": 25, "file_size_bytes": 1657 },
    "gold_seniority_distribution": { "records_count": 6, "file_size_bytes": 1265 },
    "gold_salary_benchmarks": { "records_count": 6, "file_size_bytes": 2271 },
    "gold_source_reliability": { "records_count": 1, "file_size_bytes": 2170 },
    "gold_data_quality_trends": { "records_count": 3, "file_size_bytes": 2351 }
  }
}
```

### Analysis of Mixed-Generation Exposure Risk:
While `gold/latest_generation.json` provides an explicit manifest contract with `generation_id`, file sizes, and record counts for consumers that check generation readiness:
- Standard ad-hoc Athena queries directly querying `jobmarket_lakehouse.gold_*` tables read from `s3://.../gold/{table_name}/`.
- Because the 10 marts are uploaded sequentially over a 1-second window (`11:18:55` to `11:18:56`), an uncoordinated Athena query issued in that exact sub-second window could observe a partial generation.
- **Architectural Recommendation:** Downstream dashboards or ELT jobs should inspect `latest_generation.json` before querying Gold tables, or convert Gold marts from raw Parquet to Iceberg v2 tables in a future milestone.

---

## G. Operational Safety & Scheduling Gate Audit

| State Phase | Gate Configuration | Effective Pipeline Behavior | Evidence / Verification |
|---|---|---|---|
| **Before Test** | Secret unset | Scheduled cron runs in `DRY-RUN` simulation | `gh secret list` showed only `AWS_ROLE_ARN` |
| **During Test** | Secret temporarily armed (`true`) | Single manual dispatch executed in `LIVE` mode | Run `41435631804` executed with OIDC credentials |
| **After Test** | Secret deleted immediately | Scheduled cron forced to `DRY-RUN` simulation | `gh secret delete` executed; `gh secret list` verified clean |
| **Concurrency** | `jobmarket-lakehouse-pipeline` | Overlapping executions blocked | Runner queued; `cancel-in-progress: false` |
| **Automatic Retry** | Disabled | Zero automatic retries attempted | Exactly 1 run attempt executed (`attempt: 1`) |

---

## H. FinOps & Cost Audit

| Resource / Dimension | Baseline (Pre-Run) | Observed (Post-Run) | Delta | Estimated Cost (USD) |
|---|---:|---:|---:|---:|
| **S3 Total Objects** | 233 | **261** | **+28 objects** | — |
| **S3 Storage Volume** | 12,983,834 B (~12.38 MB) | **14,081,477 B (~13.43 MB)** | **+1,097,643 B (~1.05 MB)** | < \$0.00003 / mo |
| **S3 PUT Requests** | — | 28 PUTs | +28 | \$0.00014 |
| **AWS Glue Catalog** | 14 tables | 14 tables (4 metadata updates) | 0 tables added | Free tier eligible |
| **Amazon Athena** | 0 queries | 0 queries | 0 queries | **\$0.00000** |
| **GitHub Actions** | — | 1m 30s runtime | 1m 30s | Included in free quota |
| **Total Stage 5.6B Spend**| — | — | — | **$\approx \$0.00017\text{ USD}$ (~₹0.015 INR)** |

---

## I. Automated Validation Results (Local Testing)

Following cloud reconciliation, the full offline test and validation suite was executed against local and mocked environments:

| Test Suite / Validator | Target | Baseline | Observed | Verdict |
|---|---|:---:|:---:|:---:|
| **Full Python Test Suite** | `pytest tests/` (17 test modules) | 113 passed | **113 passed** in 35.15s | **PASS** |
| **Hardening Tests** | `test_production_hardening.py` | 5 passed | **5 passed** in 7.76s | **PASS** |
| **Athena SQL Queries** | `test_athena_queries.py` (DuckDB) | 16/16 passed | **16/16 passed** | **PASS** |
| **Terraform Formatting** | `terraform fmt -check` | Clean | Clean (0 changes) | **PASS** |
| **Terraform Validation**| `terraform validate` | Valid | `Success! The configuration is valid.` | **PASS** |
| **Terraform Drift** | `terraform plan` | Zero drift | `No changes. Infrastructure matches.` | **PASS** |
| **Workflow YAMLs** | 8 files in `.github/workflows/` | 8 valid | **8 valid** | **PASS** |
| **Credential Security** | `scripts/scan_secrets.py` | 0 secrets | **0 detected secrets** | **PASS** |

---

## J. Final Verification Decision

### Verdict: **PASS**

All requirements for Stage 5.6B have been completely satisfied:
1. Exactly **ONE** controlled live scheduled-path run was dispatched.
2. Ingested exactly 20 records from `arbeitnow` within bounded quotas.
3. Silver Iceberg postings advanced from 457 to **464** with zero duplicate canonical IDs.
4. Silver Iceberg skills advanced from 1,357 to **1,367**.
5. Audit tables `silver_ingestion_runs` and `silver_data_quality` preserved history and advanced from 2 to **3** records.
6. Published atomic Gold generation manifest `gold/latest_generation.json` and refreshed all 10 Gold analytical marts.
7. Scheduled live execution gate `SCHEDULED_LIVE_AUTHORIZED` was **immediately deleted and confirmed disabled**.
8. Zero infrastructure drift and zero paid Athena queries.
9. All 113 automated tests passed.

---

> [!IMPORTANT]
> **Halting Constraint:** The single authorized live test has finished and the live scheduling gate is **DISABLED**. Execution is now **HALTED**. No further live runs will be dispatched, and scheduled daily ingestion remains in safe dry-run simulation mode.
