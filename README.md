# JobMarket Lakehouse — Production Cloud Data Engineering Platform

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Apache Iceberg](https://img.shields.io/badge/lakehouse-Apache%20Iceberg-blue)](https://iceberg.apache.org/)
[![AWS Data Stack](https://img.shields.io/badge/AWS-S3%20%7C%20Glue%20%7C%20Athena-orange)](https://aws.amazon.com/)
[![Tests](https://img.shields.io/badge/tests-283%20passed-brightgreen.svg)]()
[![Monitoring](https://img.shields.io/badge/Observability-Local--First%20%7C%20Zero%20Spend-blue)](docs/MONITORING_ARCHITECTURE.md)
[![Dashboard](https://img.shields.io/badge/Streamlit-Dashboard-ff4b4b.svg)](dashboard/app.py)
[![REST API](https://img.shields.io/badge/FastAPI-REST%20API%20v1-009688.svg)](api/main.py)
[![AWS S3 Deployed](https://img.shields.io/badge/S3%20Bucket-jobmarket--lakehouse--dev--3ef1081d-success)](https://aws.amazon.com/)

**JobMarket Lakehouse** is an automated cloud data platform that collects job postings from heterogeneous recruitment APIs, standardizes data models into a unified schema, validates quality with rigorous data governance rules, and manages Bronze, Silver, and Gold lakehouse tables powered by **Apache Iceberg**, **AWS S3**, **AWS Glue**, and **Amazon Athena**.

> 📖 **Canonical Engineering Reference:** See the comprehensive [Project Master Summary](docs/PROJECT_MASTER_SUMMARY.md) for full architecture, data contracts, historical stages, cloud baselines, and production readiness.

---

## Production Monitoring, Observability & Alerting (Stage 7)

The platform includes an automated, local-first monitoring and alerting runtime (`monitoring/`) that continuously evaluates 8 operational subsystems, applies 20 deterministic alert rules, persists deduplicated alert state in SQLite, and provides operator diagnostics across CLI and UI interfaces with **$0.00 cloud query spend**.

### Key Capabilities
- **8 Monitored Subsystems:** Raw Ingestion Pipelines, Source Providers (8 adapters), Data Freshness, Incremental Checkpoints (CDC), Apache Iceberg Silver Tables (4 tables), Gold Mart Invariants (10 marts), FastAPI Service Readiness, Streamlit Dashboard Health, and FinOps Guardrails.
- **20 Deterministic Alert Rules:** Stable `SHA256` alert fingerprinting, occurrence counting, automatic lifecycle resolution (`ACTIVE` ➔ `RESOLVED`), and severity escalation.
- **Fail-Closed Disarmed Scheduling Awareness:** Schedule-aware freshness rules distinguish intentional manual-only operation from pipeline failures without false alarms.
- **Multi-Format CLI & Exports:** Console summaries, JSON diagnostic snapshots, and CSV tabular output (`scripts/run_monitoring.py`).
- **Interactive UI Integration:** Dedicated **Platform Health & Ops** view in the Streamlit dashboard (`dashboard/pages/platform_health.py`).

```bash
# Run local monitoring evaluation (offline, zero cloud spend)
python scripts/run_monitoring.py --mode offline --export

# Run synthetic demo scenario verification
python scripts/run_monitoring.py --mode demo
```

> 📖 **Monitoring Documentation:** See [Monitoring Architecture](docs/MONITORING_ARCHITECTURE.md), [Alert Rules Catalog](docs/ALERT_RULES.md), [Incident Runbook](docs/MONITORING_RUNBOOK.md), and [Stage 7 Completion Report](reports/stage7_monitoring_observability.md).

---

## Production Analytics REST API (Stage 6.1)

The platform provides a high-performance, versioned (`/api/v1/`), read-only REST API built with **FastAPI** and **Pydantic v2**. It exposes all 10 validated Lakehouse Gold datasets with sub-35 ms in-process caching, server-side pagination, strict currency boundary isolation, and zero cloud costs.

### API Highlights
- **14 Endpoints**: Liveness/readiness probes (`/health/live`, `/health/ready`), generation metadata (`/api/v1/metadata`), executive KPIs (`/api/v1/overview`), and 8 analytical marts (`hiring/trends`, `companies`, `skills`, `salaries`, `locations`, `work-arrangements`, `seniority`, `sources/distribution`, `sources/reliability`, `quality/trends`).
- **In-Memory Caching & Performance**: Sub-35 ms warm response latencies with automatic generation-based cache invalidation.
- **Enterprise Security**: Defaults to `127.0.0.1:8000` (localhost binding), restrictive CORS, optional constant-time API key verification (`JOBMARKET_API_KEY`), and zero information leakage.
- **Interactive Documentation**: Built-in Swagger UI at `/docs` and ReDoc at `/redoc`.

```bash
# Launch the REST API server
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

> 📖 **API Documentation:** See [API Architecture](docs/API_ARCHITECTURE.md), [API User Guide](docs/API_USER_GUIDE.md), and [Stage 6.1 Completion Report](reports/stage6_1_read_only_analytics_api.md).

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
├── src/jobmarket/           # Ingestion engine, 18 adapters, schemas, Iceberg pipelines
├── monitoring/              # Stage 7 Monitoring engine (collectors, rules, store, formatters)
├── api/                     # Stage 6.1 FastAPI REST API (routes, services, schemas, middleware)
├── dashboard/               # Stage 6 Streamlit Analytics Dashboard (9 pages, components, filters)
├── tests/
│   ├── monitoring/          # 63 monitoring, rule, alert, and failure-injection tests (A-X)
│   ├── api/                 # 39 API integration and unit tests
│   ├── dashboard/           # 41 Dashboard smoke, AppTest, filter, and metric tests
│   ├── unit/                # Engine, pipeline, Iceberg, CDC, and quality tests
│   └── fixtures/            # Mock responses and synthetic data
├── infrastructure/          # Terraform AWS Lakehouse IaC (S3, Glue, Athena, IAM, OIDC)
├── sql/                     # Apache Iceberg DDL and Athena analytics SQL
├── docs/                    # Architecture guides, API catalog, runbooks, summaries
├── reports/                 # Formal stage verification and audit reports
├── scripts/                 # Operational CLI, monitoring, sync, and verification scripts
├── pyproject.toml           # Project build specifications & dependencies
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

## Audit regression verification

```bash
python -m pip install -e ".[dev,analytics,api]"
python -m pytest tests/unit tests/api -q
```

The API tests use the project's labeled offline demo datasets. They do not query
AWS or create production evidence. `tests/` is an explicit package so API test
names do not shadow the application. The full `python -m pytest tests -q` run
also includes monitoring checks that currently expect generated local pipeline
artifacts; a fresh clone does not include those ignored files. See `docs/audits/`
for actual results and limitations.

## Reference Web Dashboard (React + TypeScript)

A dedicated SaaS-style frontend now complements the preserved Streamlit dashboard. It connects to the existing FastAPI services and adds responsive overview/detail routes, reporting filters, isolated salary currencies, persisted monitoring, CSV/JSON exports, and explicit demo/unavailable states.

See [Web Dashboard Setup and Architecture](docs/WEB_DASHBOARD.md) for verified commands, authentication, data boundaries, testing and deployment, and [Implementation Report](docs/WEB_DASHBOARD_IMPLEMENTATION.md) for screenshots and results.

## Existing S3 Data and Automatic Refresh

The API defaults to live mode and refuses synthetic fallback. The intended source is the existing AWS/PySpark pipeline and its S3 Gold generations. The existing read-only S3 synchronizer populates the dashboard cache; the API detects promoted generations and the dashboard polls for updates. An optional public-provider collector is included but stopped and is not required for the existing deployment.

See [Real Data Operation and Activation](docs/LIVE_DATA.md) for the S3 connection, startup and readiness checks. This cloud workspace has no AWS authentication configured, so the existing cloud data has not yet been read here.
