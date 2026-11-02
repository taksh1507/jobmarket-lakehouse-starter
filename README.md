# JobMarket Lakehouse — Production Cloud Data Engineering Platform

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Apache Iceberg](https://img.shields.io/badge/lakehouse-Apache%20Iceberg-blue)](https://iceberg.apache.org/)
[![AWS Data Stack](https://img.shields.io/badge/AWS-S3%20%7C%20Glue%20%7C%20Athena-orange)](https://aws.amazon.com/)
[![Tests](https://img.shields.io/badge/tests-180%20passed-brightgreen.svg)]()
[![Dashboard](https://img.shields.io/badge/Streamlit-Dashboard-ff4b4b.svg)](dashboard/app.py)
[![AWS S3 Deployed](https://img.shields.io/badge/S3%20Bucket-jobmarket--lakehouse--dev--3ef1081d-success)](https://aws.amazon.com/)

**JobMarket Lakehouse** is an automated cloud data platform that collects job postings from heterogeneous recruitment APIs, standardizes data models into a unified schema, validates quality with rigorous data governance rules, and manages Bronze, Silver, and Gold lakehouse tables powered by **Apache Iceberg**, **AWS S3**, **AWS Glue**, and **Amazon Athena**.

> 📖 **Canonical Engineering Reference:** See the comprehensive [Project Master Summary](docs/PROJECT_MASTER_SUMMARY.md) for full architecture, data contracts, historical stages, cloud baselines, and production readiness.

---

## Interactive Analytics Dashboard (Stage 6)

The project includes an interactive, portfolio-grade analytics dashboard built with **Streamlit** and **Plotly**. It provides instant visibility into all 10 Gold analytical datasets with zero Athena query charges.

### Key Capabilities & Features

- **8 Dedicated Analytics Views:**
  1. 📊 **Executive Overview:** Lakehouse macro KPIs, hiring trends, remote share, top employers, and top skills.
  2. 📈 **Hiring Trends:** Daily hiring velocity, peak dates, and 7-day rolling average.
  3. ⚡ **Skills Intelligence:** Taxonomy demand, category filtering, keyword search, and market penetration.
  4. 🏢 **Company Hiring:** Organization hiring volumes, minimum posting filters, and market concentration.
  5. 💰 **Salary Intelligence:** Strict currency isolation (EUR/USD), compensation ranges by seniority, and sample size caveats.
  6. 🌍 **Geographic & Remote:** Regional talent hubs, workplace models (remote/hybrid/onsite), and location search.
  7. 🔌 **Source Reliability:** Connector distribution, API uptime, sync history, and error rate telemetry.
  8. 🛡️ **Data Quality & Health:** Longitudinal DQ score trends, 75.0% pass threshold cutoff, contract compliance matrix, and raw manifest inspector.
- **Dual Data Mode:** Runs on S3-synced Gold generations (`JOBMARKET_DATA_MODE=local`) or instant offline synthetic demo fixtures (`JOBMARKET_DATA_MODE=demo`).
- **Data Export:** Instant one-click CSV export on every table and JSON manifest download.

### Launching the Dashboard

```bash
# Launch interactive web application
streamlit run dashboard/app.py

# (Optional) Sync latest Gold generation from AWS S3
python scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d
```

> 📖 **Dashboard Documentation:** See [Dashboard Architecture](docs/DASHBOARD_ARCHITECTURE.md), [User Guide](docs/DASHBOARD_USER_GUIDE.md), and [Stage 6 Audit Report](reports/stage6_dashboard_implementation.md).

---

## Architecture Overview

The platform implements the **Medallion Architecture (Bronze -> Silver -> Gold)**:

```
[18 Recruitment APIs] (Greenhouse, Lever, Ashby, SmartRecruiters, Himalayas, Remotive, ...)
        │
        ▼ (Async Concurrency, Rate Limiting, Retries with Jitter, Secret-Safe Logging)
[Bronze Layer] Immutable raw API payloads stored in Amazon S3 / local filesystem
        │
        ▼ (Pydantic UnifiedJobPosting Schema, DataQualityValidator, Normalization)
[Silver Layer] Standardized, deduplicated, validated records in Apache Iceberg (Parquet)
        │
        ▼ (Analytical Aggregations & Rollups)
[Gold Layer] Analytical tables: Skill Demand, Hiring Trends, Salary Distributions, Ingestion Health
        │
        ▼
[Athena SQL & Streamlit Dashboard] Historical job-market intelligence & monitoring
```

---

## Target API Integrations (18 Sources)

Every provider is documented with its endpoint contract, authentication requirements, rate limits, and pagination behavior.

### Live Verification Status (Stage 1)

| Provider | Category | Auth Type | Board Required | Live Status | Details |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **greenhouse** | ATS Job Board | None | Yes | `WORKING` | Ingested 19 jobs (sample: `greenhouse`) |
| **lever** | ATS Job Board | None | Yes | `WORKING` | Ingested 10 jobs (sample: `leverdemo`) |
| **ashby** | ATS Job Board | None | Yes | `WORKING` | Ingested 74 jobs (sample: `Ashby`) |
| **smartrecruiters** | ATS Job Board | None | Yes | `WORKING` | Ingested 2 jobs (sample: `SmartRecruiters`) |
| **breezy** | ATS Job Board | None | Yes | `WORKING` | Ingested 1 job (sample: `breezy-hr`) |
| **himalayas** | Remote Portal | None | No | `WORKING` | Ingested 19 jobs |
| **remotive** | Remote Portal | None | No | `WORKING` | Ingested 12 jobs |
| **arbeitnow** | Remote Portal | None | No | `WORKING` | Ingested 300 jobs |
| **personio** | ATS Job Board | None (XML feed) | Yes | `EMPTY` | Reachable (HTTP 200), 0 active jobs |
| **workable** | ATS Job Board | Bearer Token | Yes | `CONFIG_REQUIRED` | Requires `WORKABLE_COMPANY` & `WORKABLE_API_KEY` |
| **recruitee** | ATS Job Board | None | Yes | `CONFIG_REQUIRED` | Requires `RECRUITEE_COMPANY` |
| **workday** | ATS Job Board | None / Tenant | Yes | `CONFIG_REQUIRED` | Requires `WORKDAY_TENANT` & `WORKDAY_SITE` |
| **rippling** | ATS Job Board | None | Yes | `CONFIG_REQUIRED` | Requires `RIPPLING_COMPANY` |
| **bamboohr** | ATS Job Board | Basic Auth | Yes | `CONFIG_REQUIRED` | Requires `BAMBOOHR_COMPANY` & `BAMBOOHR_API_KEY` |
| **teamtailor** | ATS Job Board | Header Token | No | `AUTH_REQUIRED` | Requires `TEAMTAILOR_API_KEY` |
| **adzuna** | Aggregator | API Key | No | `AUTH_REQUIRED` | Requires `ADZUNA_APP_ID` & `ADZUNA_APP_KEY` |
| **jooble** | Aggregator | API Key | No | `AUTH_REQUIRED` | Requires `JOOBLE_API_KEY` |
| **usajobs** | Gov Open Data | Header Key | No | `AUTH_REQUIRED` | Requires `USAJOBS_API_KEY` & `USAJOBS_EMAIL` |

> **Note on Verification Integrity:** The platform strictly adheres to production engineering standards. Endpoints are never marked as `WORKING` unless a live request returns actual usable job records.

---

## Setup & Quickstart (Windows PowerShell)

### 1. Initialize Virtual Environment & Dependencies

```powershell
# Clone or open workspace
cd C:\Users\dell\Desktop\projects\jobmarket-lakehouse-starter

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install in editable mode with development dependencies
python -m pip install -e .
```

### 2. Run Test Suite

```powershell
python -m pytest
```
*Executes all 76 unit and integration tests covering schema validation, normalization, data quality rules, all 18 adapters, S3 storage integration, SHA-256 checksums, PySpark Bronze-to-Silver transformations, Apache Iceberg metadata, and Gold analytical datasets.*

### 3. Run Live API Verification & Ingestion

```powershell
# Verify all 18 target sources asynchronously
python -m jobmarket verify --all

# Or verify a single source
python -m jobmarket verify --source greenhouse
python -m jobmarket verify --source lever
python -m jobmarket verify --source himalayas

# Check S3 Storage accessibility
python -m jobmarket storage-check --backend s3 --bucket <bucket-name>

# Ingest from live APIs directly to AWS S3 Lakehouse
python -m jobmarket ingest --source greenhouse --storage s3 --bucket <bucket-name>
python -m jobmarket ingest --all-working --storage s3 --bucket <bucket-name>

# Ingest to local storage
python -m jobmarket ingest --all-working --storage local

# Backward-compatible runner
python -m jobmarket.verify
```

### 4. Review Generated Artifacts

- **JSON Verification Report:** `reports/api_verification.json`
- **Markdown Verification Report:** `reports/api_verification.md`
- **Bronze Raw Payloads:** `data/raw/*.json` (immutable original API payloads)

---

## Unified Job Schema (Silver Layer)

All ingested records are validated against the `UnifiedJobPosting` Pydantic model:

- `source`: Recruitment provider (`greenhouse`, `lever`, `ashby`, etc.)
- `source_job_id`: Primary key within provider
- `company_name`: Employer name
- `job_title`: Cleaned position title
- `job_description`: HTML-stripped description
- `location` & `country`: Geographic identifiers
- `employment_type`: `FULL_TIME`, `PART_TIME`, `CONTRACT`, `INTERNSHIP`
- `workplace_type`: `REMOTE`, `HYBRID`, `ON_SITE`, `UNSPECIFIED`
- `salary_min` & `salary_max`: Cleaned salary bounds (enforcing `min <= max` and positive values)
- `salary_currency`: ISO 4217 standard 3-letter currency code (`USD`, `EUR`, `GBP`)
- `required_skills`: Extracted technology keywords (e.g. AWS, Spark, Iceberg, Python, SQL)
- `experience_level`: `ENTRY`, `MID`, `SENIOR`, `LEAD`, `EXECUTIVE`
- `posted_at` & `updated_at`: UTC timestamps
- `collected_at`: UTC timestamp of ingestion
- `job_url` & `application_url`: Web links
- `is_inferred`: Lineage map distinguishing inferred attributes from explicit source data

---

## Data Quality Governance

The `DataQualityValidator` enforces 7 automated validation rules on every ingestion batch:

1. `DQ-001`: Missing source identifier check (Critical)
2. `DQ-002`: Missing job title check (Critical)
3. `DQ-003`: Malformed URL syntax check (Warning)
4. `DQ-004`: Future / invalid timestamp detection (Error)
5. `DQ-005`: Duplicate source job ID detection within batch (Error)
6. `DQ-006`: Salary inconsistencies: negative values or `min > max` (Error)
7. `DQ-007`: Non-ISO currency code detection (Warning)

Generates quality pass rate (`%`) and weighted health score (`0.0 - 100.0`).

---

## Apache Iceberg & Athena SQL Analytics

The data lakehouse DDL and analytics queries are located in `sql/`:

- `sql/iceberg_ddl.sql`: Athena / Glue DDL for `silver_job_postings`, `gold_skill_demand`, `gold_hiring_trends`, and `gold_source_reliability`.
- `sql/gold_analytics.sql`: Analytics queries computing skill prevalence, remote vs. on-site ratios, top hiring employers, and provider reliability metrics.

---

## Repository Structure

```
jobmarket-lakehouse/
├── src/jobmarket/
│   ├── adapters/            # 18 source-specific adapters & registry
│   ├── config/              # Application settings & provider catalog
│   ├── ingestion/           # Async ingestion engine & concurrency control
│   ├── models/              # UnifiedJobPosting schema, verification, quality models
│   ├── monitoring/          # Secret-masking logger
│   ├── normalization/       # HTML sanitizers, currency, skills taxonomy
│   ├── quality/             # DataQualityValidator & rule definitions
│   ├── storage/             # Local and S3 storage abstractions
│   ├── cli.py               # Main CLI interface
│   └── verify.py            # Verification runner & legacy entry point
├── tests/
│   ├── fixtures/            # Mock HTTP responses for all 18 providers
│   ├── unit/                # Unit test suites (schema, adapters, quality, etc.)
│   └── test_verify.py       # Smoke tests
├── configs/                 # Example boards and configuration templates
├── data/
│   └── raw/                 # Bronze raw payloads saved during verification
├── reports/                 # Generated JSON & Markdown verification reports
├── scripts/                 # PowerShell execution helper scripts
├── sql/                     # Apache Iceberg DDL and Athena analytics SQL
├── docs/                    # Architecture diagrams and API catalog
├── pyproject.toml           # Project build specifications & dependencies
├── .env.example             # Environment variable template
├── .gitignore               # Git ignore rules
└── README.md                # Platform documentation
```

---

## Next Steps: Stage 2 (AWS S3 Ingestion)

1. Provision AWS S3 bronze/silver/gold buckets via Terraform (`infrastructure/terraform/`).
2. Configure AWS IAM roles with least-privilege bucket access policies.
3. Switch storage engine from `LocalStorageBackend` to `S3StorageBackend`.
4. Deploy AWS Glue Crawler to auto-register schemas in AWS Glue Data Catalog.
5. Implement PySpark transformations to process Bronze JSON into Silver Iceberg Parquet.
6. Configure Apache Airflow DAGs for scheduled daily incremental extraction.
