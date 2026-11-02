# JobMarket Intelligence — Interactive Dashboard User Guide

## 1. Quickstart & Installation

The **JobMarket Intelligence Dashboard** runs locally on your workstation using Python 3.10+ and Streamlit.

### Prerequisites

Ensure project dependencies are installed in your virtual environment:

```bash
# Activate virtual environment
.\.venv_spark\Scripts\activate   # Windows
source .venv_spark/bin/activate  # macOS / Linux

# Install dashboard requirements if not already present
pip install ".[dashboard]"
```

### Launching the Dashboard

Start the application with a single command:

```bash
streamlit run dashboard/app.py
```

The web interface will automatically open in your browser at `http://localhost:8501`.

---

## 2. Operating Modes & Data Ingestion

The dashboard supports two primary data engines, selectable either via environment variables or directly within the application's sidebar.

### Mode A: Local Lakehouse Cache (`JOBMARKET_DATA_MODE=local`)

Default production-aligned mode. Reads pre-aggregated Gold Parquet datasets synced from Amazon S3. Operates 100% offline with zero cloud credentials required during analytical exploration.

To refresh the local cache with the latest S3 generation:

```bash
python scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d
```

### Mode B: Synthetic Demo Mode (`JOBMARKET_DATA_MODE=demo`)

Generates a mathematically complete, deterministic synthetic Gold data generation on the fly. Ideal for technical interviews, offline presentations, and CI environments lacking AWS credentials.

You can switch to Demo Mode at any time using the **⚙️ Data Engine** radio toggle in the sidebar without restarting the server.

---

## 3. Interactive Analytics Views (8 Pages)

### 1. 📊 Executive Overview
- **High-Level KPIs:** Total job postings, active hiring organizations, taxonomy footprint, remote work adoption rate, and data quality contract compliance score.
- **Automated Insights:** Instant natural language summary of dominant market skills, primary hiring channels, and workplace trends.
- **Macro Visualizations:** Hiring velocity trend line, workplace flexibility donut, top employer bar chart, and top in-demand skills chart.

### 2. 📈 Hiring Trends & Velocity
- **Longitudinal Patterns:** Daily posting velocity with a 7-day rolling average to smooth weekend recruitment dips.
- **Date Range Picker:** Contextual filter allowing custom temporal window analysis.
- **Velocity Metrics:** Period volume, daily velocity, peak hiring date, and active posting days.
- **Data Export:** Download filtered daily hiring velocity as CSV.

### 3. ⚡ Skills Intelligence & Demand
- **Tech Taxonomy Demand:** Horizontal bar chart displaying the most sought-after technical skills.
- **Category Filter:** Filter by domains including `programming_languages`, `frameworks`, `cloud_platforms`, `databases`, `devops`, `ai_ml`, and `data_engineering`.
- **Search & Slider:** Real-time keyword search and Top N slider (5 to 50 skills).
- **Data Export:** Download skill penetration metrics as CSV.

### 4. 🏢 Company Hiring Insights
- **Employer Rankings:** Ranked distribution of top hiring enterprises.
- **Filters:** Search company name and set minimum posting thresholds (e.g., minimum 5 openings).
- **Market Concentration:** Real-time calculation of top-10 employer market concentration percentage.
- **Data Export:** Download organization hiring volumes as CSV.

### 5. 💰 Salary & Compensation Intelligence
- **Strict Currency Boundaries:** Explicit currency selector (`EUR`, `USD`). Currency conversion mixing is mathematically prohibited to ensure analytical integrity.
- **Compensation Bands:** Grouped range visualization showing Minimum, Median, and Maximum benchmark salaries per seniority tier.
- **Seniority Demand:** Distribution of roles by experience level (`Entry`, `Mid`, `Senior`, `Lead`, `Executive`).
- **Transparency Warning:** Prominent caveat indicating sample size disclosure constraints.
- **Data Export:** Download compensation benchmarks as CSV.

### 6. 🌍 Geographic & Remote Distribution
- **Regional Hubs:** City and country-level job concentration rankings.
- **Workplace Model Breakdown:** Proportion of Remote, Hybrid, and Onsite roles.
- **Location Search:** Substring keyword filtering across global cities and countries.
- **Data Export:** Download regional distribution data as CSV.

### 7. 🔌 Source Reliability & Ingestion Health
- **Provider Distribution:** Posting volume and percentage share across upstream ingestion sources (`arbeitnow`, `remoteok`, etc.).
- **Connector Telemetry:** Ingestion success rate, historical sync counts, and error rate tracking.
- **Data Export:** Download connector reliability telemetry as CSV.

### 8. 🛡️ Data Quality & Pipeline Health
- **Contract Compliance:** Automated validation matrix verifying all 10 Gold datasets against schema definitions and non-negativity bounds.
- **Quality Score History:** Longitudinal quality trend line with a 75.0% pass threshold cutoff.
- **Manifest Inspector:** Interactive JSON viewer and downloader for `latest_generation.json`.
- **Data Export:** Export full generation manifest as JSON.

---

## 4. Troubleshooting & FAQ

### Q: Why do I see "No local datasets found"?
**A:** Run `python scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d` to download the active Gold generation from S3. Alternatively, toggle the sidebar to **🧪 Synthetic Demo Mode** to preview the dashboard instantly.

### Q: Does running the dashboard incur AWS Athena query charges?
**A:** **No.** The dashboard never executes Athena queries. All charts, filters, and KPI cards operate locally on Parquet files using Pandas, PyArrow, and DuckDB.

### Q: Why are salary benchmarks in EUR and USD separated?
**A:** Combining unstandardized salary numbers across currencies without point-in-time exchange rates produces misleading benchmarks. The dashboard enforces strict currency boundaries to preserve analytical fidelity.

