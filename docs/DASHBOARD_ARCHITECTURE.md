# JobMarket Intelligence — Dashboard Architecture Specification

## 1. Overview & Architectural Goals

The **JobMarket Intelligence Dashboard** is an enterprise-grade, interactive analytics application built using Streamlit, Plotly, Pandas, and PyArrow. It provides high-fidelity visibility into the AWS JobMarket Lakehouse without incurring runtime AWS query or infrastructure costs.

### Core Architectural Principles

1. **Zero-Cost Cloud Lakehouse Analytics (FinOps-First):**
   - Traditional business intelligence tools issue direct queries against cloud data warehouses (e.g., Amazon Athena), incurring per-scan costs (\$5.00 per TB scanned).
   - JobMarket Intelligence eliminates ongoing query charges by synchronizing pre-aggregated Gold Parquet marts down to a local read-only cache and executing all analytical aggregations, filters, and chart renders via in-memory Pandas and PyArrow.
2. **Deterministic Dual-Mode Operation:**
   - **Local Lakehouse Mode (`local` / `s3_synced`):** Consumes actual S3-synced Gold generations (`gold_gen_<timestamp>_<hash>`) verified against lakehouse manifests. Operates completely offline with zero AWS credentials.
   - **Synthetic Demo Mode (`demo`):** Generates mathematically consistent, deterministic synthetic Gold datasets on the fly, enabling portfolio presentations, hiring manager reviews, and headless CI test suites in environments lacking cloud access.
3. **Strict Data Boundary Separation:**
   - Pre-aggregated Gold marts are intentionally distinct. Cross-filtering between independent dimensions is prohibited at the UI level to prevent mathematically invalid aggregations.
   - Strict currency boundaries: Compensation data in EUR and USD are isolated; multi-currency averages are forbidden.

---

## 2. End-to-End Data Flow

```
[AWS Cloud Storage]
  │
  ├── s3://jobmarket-lakehouse-dev-3ef1081d/gold/latest_generation.json (Read-Only)
  └── s3://jobmarket-lakehouse-dev-3ef1081d/gold/{dataset}/{dataset}.parquet (Read-Only)
        │
        ▼ (scripts/sync_dashboard_gold.py via Boto3 / Local S3 Client)
[Local Lakehouse Cache]
  │
  ├── .cache/jobmarket/generations/{generation_id}/*.parquet
  └── .cache/jobmarket/current.json (Pointer to active generation)
        │
        ▼ (dashboard/data/loader.py: load_dashboard_data)
[In-Memory Data Bundle & Validation Engine]
  │
  ├── dashboard/data/validator.py (Schema contracts & semantic invariant checks)
  ├── dashboard/data/metrics.py (Zero-division safe KPI formulas)
  └── dashboard/data/filters.py (Page-specific contextual filter predicates)
        │
        ▼ (dashboard/app.py: Streamlit Navigation & Router)
[Interactive User Interface (Plotly + Streamlit Dark Navy Theme)]
  │
  ├── 📊 Executive Overview
  ├── 📈 Hiring Trends
  ├── ⚡ Skills Intelligence
  ├── 🏢 Company Hiring
  ├── 💰 Salary Intelligence (Strict Currency Isolation)
  ├── 🌍 Geographic & Remote
  ├── 🔌 Source Reliability
  └── 🛡️ Data Quality & Health
```

---

## 3. Directory Layout & Module Responsibilities

```
dashboard/
├── __init__.py
├── app.py                      # Main entrypoint, page routing, and theme injection
├── config.py                   # Styling palette, thresholds, and page catalog
├── styles/
│   └── theme.css               # Lakehouse dark navy stylesheet and CSS cards
├── components/
│   ├── __init__.py
│   ├── charts.py               # 10 custom Plotly visualization builders
│   ├── kpi_cards.py            # Responsive KPI metric card renderer
│   ├── navigation.py           # Sidebar router and data mode selector
│   ├── status.py               # Header status bar with generation ID and freshness
│   └── tables.py               # Styled data table presentation and CSV export
├── data/
│   ├── __init__.py
│   ├── exports.py              # CSV bytes and JSON metadata serialization
│   ├── filters.py              # Contextual page-specific filter predicates
│   ├── loader.py               # DataBundle loader (S3 cache, local, demo)
│   ├── metrics.py              # Pure KPI computation engine (null & div-0 safe)
│   └── validator.py            # Schema contract & semantic integrity validator
├── fixtures/
│   ├── README.md               # Fixture generator documentation
│   └── demo_fixtures.py        # Deterministic synthetic Gold dataset generator
└── pages/
    ├── __init__.py
    ├── overview.py             # Executive Overview
    ├── hiring_trends.py        # Daily hiring velocity and longitudinal patterns
    ├── skills.py               # Tech taxonomy demand and category filtering
    ├── companies.py            # Organization hiring volume and market concentration
    ├── salaries.py             # Compensation bands with strict currency boundaries
    ├── geography.py            # Regional clusters and workplace models
    ├── sources.py              # Connector telemetry, sync history, and error rates
    └── data_quality.py         # DQ contract compliance and manifest inspector
```

---

## 4. Analytical Data Contracts (10 Gold Marts)

| Dataset Name | Granularity | Key Metrics / Dimensions | Primary View |
| :--- | :--- | :--- | :--- |
| `gold_daily_hiring_trends` | Daily | `posting_date`, `total_postings`, `remote_share_pct` | Hiring Trends |
| `gold_company_hiring_volume` | Employer | `company_name`, `total_postings`, `remote_pct` | Company Insights |
| `gold_source_posting_distribution`| Provider | `source`, `total_postings`, `percentage` | Sources / Overview |
| `gold_remote_vs_onsite` | Workplace | `workplace_type`, `job_count`, `percentage` | Geography / Overview |
| `gold_skill_demand` | Skill | `skill_name`, `skill_category`, `demand_count` | Skills Intelligence |
| `gold_location_distribution` | City/Region| `location`, `job_count`, `percentage` | Geographic Distribution |
| `gold_seniority_distribution` | Experience | `experience_level`, `job_count`, `percentage` | Salary Intelligence |
| `gold_salary_benchmarks` | Level x Curr| `currency`, `experience_level`, `avg_salary_min`, `avg_salary_max` | Salary Intelligence |
| `gold_source_reliability` | Connector | `source`, `successful_syncs`, `error_rate`, `uptime_pct`| Source Reliability |
| `gold_data_quality_trends` | Execution | `execution_id`, `quality_score`, `pass_threshold` | Data Quality & Health |

---

## 5. Security & Isolation Boundaries

1. **Read-Only Data Access:**
   - Synchronization (`scripts/sync_dashboard_gold.py`) requests only `s3:GetObject` and `s3:ListBucket` permissions.
   - Zero cloud write operations, zero Iceberg metadata mutations, and zero Athena execution API calls.
2. **Credential Safety:**
   - When running locally in `local` or `demo` mode, no AWS credentials or IAM permissions are required.
   - All exported CSV and JSON artifacts strictly omit internal credentials, AWS keys, and unmasked identifiers. AWS Account IDs are masked as `163362******`.
3. **Deterministic Memory Management:**
   - Streamlit caching (`@st.cache_data(ttl=300)`) caches the loaded `DataBundle` in memory, avoiding redundant filesystem I/O across page switches.

