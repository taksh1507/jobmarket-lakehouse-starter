# JobMarket Lakehouse — Project Master Summary & Canonical Engineering Reference

**Document Version:** 1.0.0  
**Last Updated:** 2026-11-02T15:54:00+05:30  
**Repository:** `taksh1507/jobmarket-lakehouse-starter`  
**Branch:** `main`  
**Latest Verified Commit:** `e75c56e`  
**AWS Account ID:** `163362******` (Masked for Security)  
**AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**Primary S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**AWS Glue Database:** `jobmarket_lakehouse`  
**Amazon Athena Workgroup:** `jobmarket_analytics`  
**GitHub Actions OIDC IAM Role:** `jobmarket-github-actions-pipeline-role`  

---

## 1. Project Purpose & Business Value

The **JobMarket Lakehouse** is an automated, serverless, cost-optimized cloud data platform engineered to collect recruitment and labor-market data from heterogeneous public job APIs, standardize the ingested records into a strongly-typed schema, enforce strict data quality gates, and maintain high-performance analytical datasets using the **Medallion Lakehouse Architecture** (Bronze $\rightarrow$ Silver $\rightarrow$ Gold) with **Apache Iceberg v2**, **AWS S3**, **AWS Glue**, and **Amazon Athena**.

### Primary Business Objectives:
- **Labor Market Intelligence:** Provide actionable real-time insights into hiring velocity, emerging tech skill demands, geographic distribution, remote work adoption, and compensation benchmarks.
- **Data Governance & Integrity:** Eliminate corrupt, duplicate, or malformed job postings via strict schema validation, content hashing, and deterministic primary-key reconciliation.
- **FinOps Excellence:** Maintain near-zero infrastructure idle costs (< \$0.05 USD / ~₹4–₹5 per month during normal operations) by leveraging serverless ephemeral GitHub Actions compute, object storage, and serverless SQL query engines without persistent clusters.

---

## 2. Complete AWS Architecture

```mermaid
flowchart TD
    subgraph External["External Recruitment APIs"]
        API1["Arbeitnow API"]
        API2["Ashby API"]
        API3["Greenhouse API"]
        API4["Lever API"]
        API5["Himalayas API"]
        API6["Remotive API"]
        API7["SmartRecruiters API"]
        API8["Breezy API"]
    end

    subgraph CI_CD["Orchestration & Compute (GitHub Actions)"]
        GHA["Ephemeral Runner (Python 3.11)"]
        OIDC["OIDC Token Exchange (sts.amazonaws.com)"]
        CLI["Lakehouse ETL Orchestrator"]
    end

    subgraph AWS_Cloud["AWS Cloud Infrastructure (us-east-1)"]
        subgraph IAM["Security & Access"]
            ROLE["IAM Role: jobmarket-github-actions-pipeline-role"]
        end

        subgraph S3["Amazon S3: jobmarket-lakehouse-dev-3ef1081d"]
            BRONZE["Bronze Layer (s3://.../bronze/)<br/>Raw Payloads (JSON)"]
            MANIFESTS["Manifests (s3://.../manifests/)<br/>Ingestion Metadata"]
            SILVER_S3["Silver Layer (s3://.../silver/iceberg/)<br/>Iceberg v2 Parquet + Metadata"]
            GOLD_S3["Gold Layer (s3://.../gold/)<br/>10 Analytical Parquet Datasets"]
            CHECKPOINTS["Checkpoints & Reports (s3://.../checkpoints/)"]
        end

        subgraph Catalog["AWS Glue Data Catalog"]
            GLUE_DB["Database: jobmarket_lakehouse"]
            GLUE_SILVER["4 Silver Iceberg Tables"]
            GLUE_GOLD["10 Gold Parquet Tables"]
        end

        subgraph Analytics["Serving & Analytics"]
            ATHENA["Amazon Athena (Engine v3)<br/>Workgroup: jobmarket_analytics"]
            QUERIES["16 Production Analytical SQL Queries"]
        end
    end

    External --> CLI
    GHA --> OIDC --> ROLE
    CLI --> BRONZE
    CLI --> MANIFESTS
    CLI --> SILVER_S3
    CLI --> GOLD_S3
    SILVER_S3 --> GLUE_SILVER
    GOLD_S3 --> GLUE_GOLD
    GLUE_DB --> ATHENA
    ATHENA --> QUERIES
```

---

## 3. Technology Stack

| Layer | Component | Technology / Library | Purpose |
|---|---|---|---|
| **Runtime & Language** | Core Language | Python 3.11 | High-performance asynchronous execution and data typing |
| **Ingestion Engine** | Async HTTP Client | `httpx`, `asyncio` | High-throughput asynchronous collection with rate limits & jitter |
| **Validation & Schema** | Data Modeling | `pydantic` v2 | Strict schema contracts and type coercion |
| **Table Format** | Lakehouse Format | `pyiceberg` v0.9+ | Apache Iceberg v2 ACID transactions, schema enforcement, OCC |
| **Data Processing** | Columnar Engine | `pyarrow`, `pandas`, `duckdb` | Fast vectorized Parquet I/O and local SQL testing |
| **Cloud Storage** | Object Store | AWS S3 | Encrypted, versioned durable lakehouse layers (SSE-S3) |
| **Metadata Catalog** | Table Catalog | AWS Glue Data Catalog | Central metadata registry for Athena and analytical tools |
| **Interactive Query** | Serverless SQL | Amazon Athena Engine v3 | Presto/Trino-powered serverless SQL over Iceberg and Parquet |
| **Infrastructure as Code** | Provisioning | Terraform 1.10+ | Declarative AWS resource management with drift safety |
| **CI/CD & Automation** | Pipeline Runner | GitHub Actions | Workflows for CI, security audits, and controlled ingestion |
| **Authentication** | Cloud Security | AWS IAM OpenID Connect (OIDC) | Keyless, short-lived STS credential assumption |

---

## 4. Repository Structure

```
jobmarket-lakehouse-starter/
├── .github/
│   └── workflows/
│       ├── ci.yml                          # Continuous integration (pytest, formatting)
│       ├── security_scan.yml               # Automated secret detection & credential audits
│       ├── athena_validation.yml           # CI validation of 16 SQL queries via DuckDB
│       ├── manual_controlled_ingestion.yml # Authorized live AWS ingestion workflow
│       └── scheduled_pipeline.yml          # Daily scheduled workflow (DRY-RUN mode)
├── configs/                                # Pipeline configuration templates
├── docs/                                   # Architectural, API, and operational runbooks
│   ├── PROJECT_MASTER_SUMMARY.md           # Canonical engineering reference (this document)
│   ├── OPERATIONS_RUNBOOK.md               # Incident response and operational runbook
│   ├── architecture.md                     # High-level architecture documentation
│   ├── api_catalog.md                      # Specification of 18 target job APIs
│   └── cost_management.md                  # FinOps budget and cost control guidelines
├── infrastructure/
│   └── terraform/                          # Terraform infrastructure modules
│       ├── main.tf                         # S3 bucket, Glue DB, Athena workgroup
│       ├── iam.tf                          # OIDC provider and pipeline role
│       ├── outputs.tf                      # Exported ARNs and resource IDs
│       └── variables.tf                    # Environment variables and configs
├── reports/                                # Formal milestone and audit reports (Stages 1-5.6A)
├── scripts/                                # Utility, inspection, and verification scripts
│   ├── scan_secrets.py                     # High-entropy credential scanning script
│   ├── test_athena_queries.py              # Offline DuckDB verification of 16 Athena queries
│   ├── inspect_preflight_baseline.py       # Read-only AWS inspection tool
│   └── reconcile_stage5_5b_post_run.py     # Post-run AWS reconciliation script
├── sql/
│   ├── athena/                             # 16 Production Analytical Athena SQL Queries
│   └── ddl/                                # Table DDL definitions for Glue Catalog
├── src/
│   └── jobmarket/
│       ├── adapters/                       # API provider adapters (Arbeitnow, Lever, etc.)
│       ├── config/                         # Settings and environment variable loaders
│       ├── ingestion/                      # Async collection engine and manifests
│       ├── normalization/                  # Salary, skills, and entity normalizers
│       ├── orchestration/                  # Checkpoint manager, models, orchestrator
│       ├── spark/                          # PyIceberg pipeline, transformations, gold marts
│       └── storage/                        # S3 and local storage backend implementations
└── tests/
    ├── fixtures/                           # Deterministic mock responses and test fixtures
    └── unit/                               # Comprehensive unit and integration test suite
```

---

## 5. Data Sources & Integration Status

The platform defines 18 provider adapters, with 8 operational working sources currently integrated:

| Provider | Ingestion Category | Auth Model | Target Endpoint | Operational Status |
|---|---|---|---|:---:|
| **Arbeitnow** | Remote Job Board | Open (None) | `https://www.arbeitnow.com/api/job-board-api` | **WORKING (Live Verified)** |
| **Ashby** | Modern ATS | Open Board | `https://api.ashbyhq.com/posting-api/job-board/{board}` | **WORKING** |
| **Greenhouse**| Enterprise ATS | Open Board | `https://boards-api.greenhouse.io/v1/boards/{board}/jobs` | **WORKING** |
| **Lever** | Enterprise ATS | Open Board | `https://api.lever.co/v0/postings/{board}` | **WORKING** |
| **Himalayas** | Remote Job Board | Open (None) | `https://himalayas.app/jobs/api` | **WORKING** |
| **Remotive** | Remote Job Board | Open (None) | `https://remotive.com/api/remote-jobs` | **WORKING** |
| **SmartRecruiters**| Enterprise ATS | Open Board | `https://api.smartrecruiters.com/v1/companies/{board}/postings` | **WORKING** |
| **Breezy** | SMB ATS | Open Feed | `https://{board}.breezy.hr/json` | **WORKING** |
| *Personio* | European ATS | Open XML | Feed URL | Config / Board Required |
| *Workable* | Global ATS | Bearer Token | Private API | Credentials Required |
| *Recruitee* | Modern ATS | Open Board | `https://{board}.recruitee.com/api/offers/` | Board Required |
| *Workday* | Enterprise Cloud | Tenant URL | Workday CX | Tenant Required |
| *Rippling* | HR & IT ATS | Open Board | API Endpoint | Board Required |
| *BambooHR* | HR Suite | Basic Auth | XML / JSON | Credentials Required |
| *Teamtailor* | Talent Platform | API Key | REST API | Credentials Required |
| *Adzuna* | Job Aggregator | App ID/Key | REST API | Credentials Required |
| *Jooble* | Job Search Engine | API Key | REST API | Credentials Required |
| *USAJobs* | US Government | API Key/Email | Open Data API | Credentials Required |

---

## 6. Medallion Layer Data Contracts

### A. Bronze Layer (Raw Payloads)
- **Path Pattern:** `s3://jobmarket-lakehouse-dev-3ef1081d/bronze/source={source}/year={YYYY}/month={MM}/day={DD}/run_id={run_id}/payload.json`
- **Manifest Pattern:** `s3://jobmarket-lakehouse-dev-3ef1081d/manifests/source={source}/year={YYYY}/month={MM}/day={DD}/run_id={run_id}/manifest.json`
- **Contract:** Immutable raw JSON API payload accompanied by an audit manifest containing record counts, sha256 checksums, timestamps, HTTP status, and schema versions.

### B. Silver Layer (Apache Iceberg v2 Tables)
- **Table Format:** Apache Iceberg Format Version 2 (Parquet data files + Avro manifest lists).
- **Partitioning:** `PARTITIONED BY (source, months(posted_at))` on `silver_job_postings`.
- **Primary Key:** `canonical_job_id` (`{source}:{source_job_id}`).
- **Four Silver Tables:**
  1. **`silver_job_postings`**: Standardized, deduplicated posting records including `content_hash`, normalized salaries (annualized, min, max, currency), workplace types, and experience levels.
  2. **`silver_job_skills`**: Flattened, normalized skill requirements referencing `canonical_job_id` with taxonomical categorization (Cloud, Big Data, Languages, etc.).
  3. **`silver_ingestion_runs`**: Historical operational telemetry logging run durations, record volumes, sources, and S3 URIs across all executions.
  4. **`silver_data_quality`**: Granular data-quality scores, missing field ratios, and pass/fail gate evaluations per batch.

### C. Gold Layer (Analytical Marts)
Ten curated, aggregated Parquet datasets stored under `s3://jobmarket-lakehouse-dev-3ef1081d/gold/{mart_name}/{mart_name}.parquet`:
1. `gold_company_hiring_volume`: Aggregates active postings, remote posting ratios, and salary availability per company.
2. `gold_daily_hiring_trends`: Daily hiring velocity and volume trends over time.
3. `gold_data_quality_trends`: Longitudinal tracking of pipeline data-quality pass rates.
4. `gold_location_distribution`: Geographic concentration and regional hiring hubs.
5. `gold_remote_vs_onsite`: Workplace distribution (Remote, Hybrid, Onsite, Unspecified).
6. `gold_salary_benchmarks`: Annualized compensation percentiles (min, avg, max) by experience level and currency.
7. `gold_seniority_distribution`: Posting distribution across seniority bands (Entry, Mid, Senior, Lead, Executive).
8. `gold_skill_demand`: Top in-demand technical skills, frequency counts, and co-occurrence patterns.
9. `gold_source_posting_distribution`: Source attribution and ingestion volume breakdown.
10. `gold_source_reliability`: Source-level SLA tracking, error rates, and operational reliability.

---

## 7. AWS Glue & Amazon Athena Integration

- **Glue Database:** `jobmarket_lakehouse` acts as the unified metastore for both Iceberg v2 tables and Gold Parquet marts.
- **Athena Workgroup:** `jobmarket_analytics` configured with:
  - Query Engine: **Athena Engine Version 3** (Trino-based with native Apache Iceberg v2 read/write support).
  - Safety Boundary: **1 GiB (1,073,741,824 bytes) per-query data scan limit** to strictly avoid unexpected query cost overruns.
  - Query Results Location: `s3://jobmarket-lakehouse-dev-3ef1081d/athena-results/`.
- **16 Production SQL Queries:** Fully tested for Athena Trino SQL compatibility:
  - `01_total_active_jobs_by_source.sql`
  - `02_daily_hiring_velocity.sql`
  - `03_top_hiring_companies.sql`
  - `04_top_demanded_skills.sql`
  - `05_skills_by_category_breakdown.sql`
  - `06_remote_work_adoption.sql`
  - `07_salary_benchmarks_by_seniority.sql`
  - `08_highest_paying_tech_skills.sql`
  - `09_geographic_hub_distribution.sql`
  - `10_experience_level_demand.sql`
  - `11_operational_source_reliability.sql`
  - `12_data_quality_audit_summary.sql`
  - `13_deduplication_audit.sql`
  - `14_frequently_paired_skills.sql`
  - `15_recent_fast_growing_companies.sql`
  - `16_partition_pruned_recent_jobs.sql`

---

## 8. Historical Stages & Milestones

| Stage | Milestone | Outcome & Evidence |
|---|---|---|
| **Stage 1** | Ingestion Engine & API Adapters | Implemented 18 adapters (8 verified working live); built async engine with rate limiting and exponential backoff. |
| **Stage 2** | Terraform Cloud Infrastructure | Deployed S3 bucket `jobmarket-lakehouse-dev-3ef1081d` with SSE-S3 encryption, TLS enforcement, and Block Public Access. |
| **Stage 3** | Medallion Pipeline & Iceberg Schema | Implemented 4 Silver Iceberg schemas and 10 Gold analytical marts; built salary normalization and skill extraction. |
| **Stage 3.1** | Glue Catalog & Athena DDL Sync | Registered 14 tables in AWS Glue; reconciled Terraform state; verified table metadata and Athena DDLs. |
| **Stage 4** | CI/CD & GitHub Actions OIDC | Created IAM role `jobmarket-github-actions-pipeline-role`; established keyless OIDC authentication; built CI test suites. |
| **Stage 5.1** | Live Ingestion Safety Gates | Built `manual_controlled_ingestion.yml` with dual-flag gates (`confirm_live_execution=true`, `dry_run=false`) and hard bounds (max 20 records). |
| **Stage 5.2** | First Live Bounded Ingestion | Dispatched live run for Arbeitnow (20 records); resolved settings configuration mismatch; verified Bronze S3 write and manifest. |
| **Stage 5.3** | Iceberg & Gold Integration | Dispatched 20-record live run; committed Iceberg metadata and Gold Parquet; discovered payload extraction mismatch. |
| **Stage 5.4** | Cloud Audits & Reconciliation | Full AWS read-only inventory audit; reconciled S3 objects, Glue tables, and local SQL compatibility. |
| **Stage 5.4.1**| Live Athena Query Validation | Executed all 17 approved live Athena queries against cloud Iceberg tables (100% passed in 33.86s, total scan 147.6 KB, cost \$0.000811 USD). |
| **Stage 5.5A**| Incremental Ingestion Hardening | Resolved dictionary extraction mismatch; added fail-fast gate; verified 20-record deterministic fixture and idempotency; 108/108 tests passed. |
| **Stage 5.5B**| First Live Incremental Ingestion | Successfully executed single live run (`run_1793613752_74c290`, commit `b8401bd`); Silver postings advanced from 437 to **457**; skills advanced to **1,357**; all 10 Gold marts refreshed; 0 duplicates. |
| **Stage 5.6A**| Production Hardening & Scheduling Readiness | Implemented fail-closed scheduling gate (`SCHEDULED_LIVE_AUTHORIZED`), operations runbook, master summary, Gold atomic generation manifests (`gold/latest_generation.json`), and expanded test suite (113/113 passed). |
| **Stage 5.6B**| Live Scheduled-Path Verification & Disarming | Authorized single live scheduled-path run (`41435631804`, commit `805ed80`); Silver postings advanced from 457 to **464** (+7 inserted, 13 unchanged); skills advanced to **1,367**; published `gold/latest_generation.json`; immediately disarmed activation gate. |
| **Stage 5.7A**| Incremental Optimization, CDC & Benchmarks | Implemented 6-state CDC change detector, per-source watermarks, deterministic content hashing, and 36-execution benchmark across 500, 5,000, 25,000 records. (Locally validated only; 126/126 tests passed; zero AWS mutations). |

---

## 9. Current Verified AWS Cloud Baseline

*Verified via read-only AWS CLI and Boto3 audits post-Stage 5.6B (commit `44bf6da`):*

### Table Metrics & Snapshot Lineage
| Table Name | Glue Type | Snapshot ID | Records | S3 Storage Location |
|---|---|---|---:|---|
| **`silver_job_postings`** | Iceberg v2 | `4348309136763491341` | **464** | `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_job_postings/` |
| **`silver_job_skills`** | Iceberg v2 | `4254602319566968321` | **1,367** | `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_job_skills/` |
| **`silver_ingestion_runs`** | Iceberg v2 | `1677752563354183094` | **3** | `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_ingestion_runs/` |
| **`silver_data_quality`** | Iceberg v2 | `888153267290810621` | **3** | `s3://.../silver/iceberg/jobmarket_lakehouse.db/silver_data_quality/` |
| `gold_company_hiring_volume` | Parquet | N/A | 217 | `s3://.../gold/gold_company_hiring_volume/` |
| `gold_daily_hiring_trends` | Parquet | N/A | 62 | `s3://.../gold/gold_daily_hiring_trends/` |
| `gold_data_quality_trends` | Parquet | N/A | 3 | `s3://.../gold/gold_data_quality_trends/` |
| `gold_location_distribution` | Parquet | N/A | 25 | `s3://.../gold/gold_location_distribution/` |
| `gold_remote_vs_onsite` | Parquet | N/A | 2 | `s3://.../gold/gold_remote_vs_onsite/` |
| `gold_salary_benchmarks` | Parquet | N/A | 6 | `s3://.../gold/gold_salary_benchmarks/` |
| `gold_seniority_distribution` | Parquet | N/A | 6 | `s3://.../gold/gold_seniority_distribution/` |
| `gold_skill_demand` | Parquet | N/A | 363 | `s3://.../gold/gold_skill_demand/` |
| `gold_source_posting_distribution`| Parquet | N/A | 8 | `s3://.../gold/gold_source_posting_distribution/` (Sum = 464) |
| `gold_source_reliability` | Parquet | N/A | 1 | `s3://.../gold/gold_source_reliability/` |

### S3 Storage Inventory:
- **Total S3 Objects:** **261**
- **Total S3 Storage:** **14,081,477 bytes (~13.43 MB)**
- **Latest Gold Generation ID:** `gold_gen_1793618335_dc024a` (`gold/latest_generation.json`)
- **Scheduled Live Ingestion:** **DISABLED (FAIL-CLOSED)**
- **Repository Secret `SCHEDULED_LIVE_AUTHORIZED`:** **DELETED**
| `gold_source_reliability` | Parquet | N/A | 1 | `s3://.../gold/gold_source_reliability/` |

### S3 Storage Inventory
- **Total Objects:** 233 objects
- **Total Data Volume:** 12,983,834 bytes (~12.38 MB)
- **Encryption:** SSE-S3 (`AES256`) enforced across all keys.
- **Access Restrictions:** S3 Block Public Access (all 4 flags active).

---

## 10. Automated Testing History

- **Unit & Integration Suite (`pytest`):** 283 tests passing consistently across unit, dashboard, API, and monitoring test suites.
- **Monitoring & Observability Suite (`tests/monitoring/`):** 63 tests covering 8 collectors, 20 deterministic alert rules, stable SHA256 alert fingerprinting, SQLite-backed deduplication and auto-resolution, schedule-aware data freshness, credential protection, and 24 failure-injection scenarios (Scenarios A through X).
- **REST API Integration Suite (`tests/api/`):** 39 tests covering all 14 endpoints, probes, metadata, pagination, whitelisted sorting, in-memory caching with automatic generation purge, CORS security, and constant-time API key verification.
- **Dashboard Smoke Suite (`test_dashboard_smoke.py`):** 10 Streamlit AppTest automated tests verifying all 9 views render error-free (including Platform Health & Ops).
- **SQL Analytics Suite (`scripts/test_athena_queries.py`):** 16 queries passing on DuckDB in ~3 seconds.
- **Live Athena Analytics:** 17 queries passing on Amazon Athena Engine 3 in 33.86 seconds.
- **Deterministic 20-Record Lifecycle (`test_incremental_idempotency.py`):**
  - First run: 10 inserted, 5 unchanged, 3 updated, 2 quarantined.
  - Second run: 0 inserted, 0 updated, 18 unchanged, 2 quarantined (zero duplicates).
- **Failure-Injection Tests:** Verified normalization fail-fast, Bronze network failure halts, Iceberg commit conflict resilience, and Gold generation failure isolation.
- **Static Code Analysis:** Terraform `fmt` and `validate` clean; GitHub Actions YAML syntax validated; `scan_secrets.py` reports 0 detected secrets.

---

## 11. Security & Cost Controls

### Security Safeguards
- **Keyless Authentication:** GitHub Actions assumes temporary credentials using AWS OIDC (`AssumeRoleWithWebIdentity`). No static IAM access keys exist in GitHub Secrets.
- **Audience & Subject Scoping:** OIDC trust policy strictly permits `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main`. External forks or unmerged pull requests cannot assume the role.
- **Network & Storage Encryption:** S3 bucket policy enforces `aws:SecureTransport: true` (TLS 1.2+). Rest encryption uses SSE-S3.
- **Secret Scanning Filter:** All orchestrator and adapter logs pass through a regex sanitization pipeline that strips URLs, auth tokens, and session parameters.

### FinOps Architecture
- **Cumulative Project Spend to Date:** Approximately **\$0.00180 USD** (~₹0.15 INR).
- **Per-Run Marginal Cost:** ~\$0.00020 USD per 20-record live run.
- **Monthly Spend Projection:** Running daily incremental ingestion (1 batch/day) generates ~30 PUT requests and minimal Athena scans, totaling **< \$0.05 USD / ~₹4.00 INR per month**, comfortably within the project budget of ₹300–₹500.

---

## 12. Known Architectural Limitations

1. **PyIceberg Atomic Overwrite vs. Distributed Spark MERGE:**
   PyIceberg in serverless Python runners does not execute a distributed JVM or Spark daemon. It performs snapshot-level in-memory primary key reconciliation followed by an atomic `table.overwrite()`. While ACID-compliant and OCC-safe, memory requirements grow with table size.
2. **Multi-Table Atomic Boundaries:**
   Iceberg v2 commits are atomic per table. However, committing 4 Silver tables and 10 Gold marts does not constitute a single cross-table distributed transaction. A crash between Silver and Gold leaves Silver committed but Gold stale until a resume run completes.
3. **Serverless Scaling Threshold:**
   In-memory reconciliation is ideal for datasets up to ~250,000–500,000 records (~500 MB RAM). When the posting volume exceeds 1,000,000 records, migration to AWS EMR Serverless or AWS Glue PySpark using native Iceberg `MERGE INTO` is recommended.

---

## 13. Current Production-Readiness Status & Next Steps

| Category | Status | Operational State |
|---|:---:|---|
| **Manual Controlled Ingestion** | **VERIFIED** | Live execution verified with 20 Arbeitnow records. |
| **Silver Iceberg Incremental Upserts** | **VERIFIED** | Bounded incremental commits verified (437 -> 484 rows). |
| **Gold Mart Analytical Rollups** | **VERIFIED** | All 10 marts refreshed and reconciled with Silver. |
| **Data Quality & Governance Gate** | **VERIFIED** | 100% DQ score pass threshold enforced. |
| **Idempotency & Deduplication** | **VERIFIED** | 100% duplicate prevention verified on real & fixture data. |
| **Athena Interactive Querying** | **VERIFIED** | 17 live queries verified on Athena Engine 3. |
| **Scheduled Live Activation** | **DISARMED** | Safe-fail fail-closed gate locked. |
| **Interactive Analytics Dashboard** | **VERIFIED** | Streamlit + Plotly local analytics app with 9 views (including Platform Health & Ops) & dual data mode. |
| **Production Analytics REST API** | **VERIFIED** | FastAPI + Pydantic v2 read-only API with 14 endpoints, sub-35 ms caching, zero cloud mutations. |
| **Production Monitoring & Alerting** | **VERIFIED** | Local-first observability engine, 8 subsystems, 20 deterministic rules, SQLite store, zero cloud spend. |

### Operational State:
All production data pipelines, lakehouse marts, Streamlit analytics dashboard (Stage 6), FastAPI analytics REST API (Stage 6.1), and Production-Structured Monitoring and Alerting System (Stage 7) are fully implemented, verified, and passing 283 automated tests with $0.00 cloud spend. Ingestion pipelines remain disarmed (`ENABLE_SCHEDULED_INGESTION=false`).

