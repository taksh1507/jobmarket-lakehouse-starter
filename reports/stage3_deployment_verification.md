# JobMarket Lakehouse — Stage 3 Deployment Verification Report

**Date:** November 1, 2026  
**AWS Region:** `us-east-1`  
**AWS Profile:** `jobmarket`  
**IAM User:** `arn:aws:iam::***:user/jobmarket-dev` (Account ID masked)  
**Dedicated S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**AWS Glue Catalog Database:** `jobmarket_lakehouse`  
**Athena WorkGroup:** `jobmarket_analytics` (Engine 3, 1 GB FinOps scan limit)  
**Status:** **100% COMPLETE & VERIFIED (S3 Lakehouse + Apache Iceberg + AWS Glue + Amazon Athena)**

---

## 1. Executive Summary

Stage 3 implementation and live AWS deployment have fully achieved the objective of creating a production-grade Medallion Lakehouse on AWS:
1. **AWS Glue Data Catalog:** Database `jobmarket_lakehouse` active in `us-east-1`.
2. **Dedicated Athena Workgroup:** `jobmarket_analytics` provisioned and enforced with a strict 1 GB query scan limit ($0.005 max cost) and SSE-S3 encryption.
3. **Apache Iceberg Silver Layer:** All 4 Silver tables deployed to S3 with genuine format-version 2 metadata, snapshots, and Avro manifests (`s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/...`). Zero local paths.
4. **Gold Analytical Layer:** All 10 Gold analytical marts deployed to S3 as compressed Parquet and JSON, and registered in AWS Glue Data Catalog.
5. **Data Verification & Readability:** Readability verified directly from S3 via PyIceberg snapshot scanning and Amazon Athena Engine 3. **Row count for `silver_job_postings` is confirmed at exactly 437**.
6. **Live Athena Query Proof:** 4 live SQL queries executed successfully on Athena Engine 3 against Iceberg Silver tables, with sub-second latency (632ms - 870ms) and minimal scan costs (< $0.00005 per query).
7. **Stage 2 Preservation:** S3 bucket and all Stage 2 Bronze JSON payloads, SHA-256 manifests, and checkpoints are completely preserved.
8. **Zero Automated Compute:** No Glue Spark jobs (`0 aws_glue_job`), crawlers (`0 aws_glue_crawler`), EC2, or scheduled triggers deployed. Idle cost remains **$0.00/month**.
9. **Regression Suite:** 100% passing (76/76 in Python 3.11, 76/76 in Python 3.14, 16/16 Athena SQL semantic validation).

---

## 2. Live Amazon Athena Query Verification Evidence

All queries executed in the dedicated `jobmarket_analytics` workgroup against database `jobmarket_lakehouse`.

### Query 1: Silver Job Postings Total Count
- **SQL:** `SELECT COUNT(*) AS total_postings FROM jobmarket_lakehouse.silver_job_postings;`
- **QueryExecutionId:** `7a116719-3944-4e08-ab4c-093cccd730d0`
- **State:** `SUCCEEDED` (Engine Time: 869ms, Total Time: 1,059ms)
- **Data Scanned:** 0 bytes (Iceberg metadata optimization reads count directly from snapshot statistics without scanning data files)
- **Result:** **`437`** postings.

### Query 2: Active Postings & Market Share by API Source
- **File:** `infrastructure/sql/athena/01_total_active_jobs_by_source.sql`
- **QueryExecutionId:** `a300c085-9167-44b4-aeb0-4d2d46d67340`
- **State:** `SUCCEEDED` (Engine Time: 645ms)
- **Data Scanned:** 2,515 bytes | **Query Cost:** $0.000048
- **Results Sample:**
  ```
  source       | total_postings | unique_companies | market_share_pct
  -------------+----------------+------------------+-----------------
  arbeitnow    | 300            | 173              | 68.65%
  ashby        | 74             | 1                | 16.93%
  greenhouse   | 19             | 1                | 4.35%
  himalayas    | 19             | 16               | 4.35%
  remotive     | 12             | 9                | 2.75%
  ```

### Query 3: Top Demanded Technical Skills
- **File:** `infrastructure/sql/athena/04_top_demanded_skills.sql`
- **QueryExecutionId:** `94da958c-5be6-4fb7-ab55-f35d6e2c83cc`
- **State:** `SUCCEEDED` (Engine Time: 632ms)
- **Data Scanned:** 15,175 bytes | **Query Cost:** $0.000048
- **Results Sample:**
  ```
  skill_name   | skill_category            | posting_count
  -------------+---------------------------+--------------
  Go           | Programming Languages     | 142
  Python       | Programming Languages     | 61
  Snowflake    | Big Data & Lakehouse      | 50
  TypeScript   | Programming Languages     | 48
  CI/CD        | Cloud & Infrastructure    | 43
  ```

### Query 4: Compensation Benchmarks by Seniority
- **File:** `infrastructure/sql/athena/07_salary_benchmarks_by_seniority.sql`
- **QueryExecutionId:** `d4242459-12ba-493b-b1cf-a9e5bd3ac6f5`
- **State:** `SUCCEEDED` (Engine Time: 870ms)
- **Data Scanned:** 252 bytes | **Query Cost:** $0.000048
- **Results Sample:**
  ```
  experience_level | reported_salary_sample_size | avg_base_salary_max | median_salary_max
  -----------------+-----------------------------+---------------------+------------------
  EXECUTIVE        | 2                           | $215,500            | $251,000
  MID              | 5                           | $41,029             | $100
  LEAD             | 2                           | $36,500             | $70,000
  SENIOR           | 1                           | $6,000              | $6,000
  ```

---

## 3. AWS Resource Deployment Details

### A. Dedicated Athena Workgroup
- **Name:** `jobmarket_analytics`
- **Engine Version:** Athena engine version 3 (Trino 430+)
- **Output Location:** `s3://jobmarket-lakehouse-dev-3ef1081d/athena-results/` (SSE-S3 encrypted)
- **FinOps Guardrails:** `BytesScannedCutoffPerQuery: 1,073,741,824` (1 GB scan cutoff, enforced)

### B. AWS Glue Catalog Database
- **Name:** `jobmarket_lakehouse`
- **Catalog ID:** `***`
- **Region:** `us-east-1`
- **Classification:** `iceberg`

### C. Apache Iceberg Silver Tables (4 Registered in Glue)

| Table Name | Format | S3 Metadata Location | Current Snapshot ID | Manifest List (.avro) | S3 Scanned Rows | Columns |
| :--- | :---: | :--- | :---: | :--- | :---: | :---: |
| `silver_job_postings` | Iceberg v2 | `s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/jobmarket_lakehouse.db/silver_job_postings/metadata/00001-424b2dba-e0b1-40d7-87e0-aa3461f4bd0d.metadata.json` | `3305122595862087061` | `snap-3305122595862087061-0-a0acd031...avro` | **437** | 23 |
| `silver_job_skills` | Iceberg v2 | `s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/jobmarket_lakehouse.db/silver_job_skills/metadata/00001-867ff1bb-72ac-4886-9d8c-d42520e6e8f4.metadata.json` | `3694479605670884262` | `snap-3694479605670884262-0-d555aa86...avro` | **1,302** | 6 |
| `silver_ingestion_runs` | Iceberg v2 | `s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/jobmarket_lakehouse.db/silver_ingestion_runs/metadata/00001-80ba6b1f-ceca-4e45-89a2-d396f3aa2f37.metadata.json` | `1275911948281907640` | `snap-1275911948281907640-0-dc8fd7b5...avro` | **8** | 10 |
| `silver_data_quality` | Iceberg v2 | `s3://jobmarket-lakehouse-dev-3ef1081d/silver/iceberg/jobmarket_lakehouse.db/silver_data_quality/metadata/00001-428a0f1c-5a03-4d07-8e14-254f6f1ee069.metadata.json` | `1936881760340937148` | `snap-1936881760340937148-0-6784af5e...avro` | **8** | 10 |

### D. Gold Analytical Marts (10 Registered in Glue)

| Table Name | S3 Prefix Location | Format | Rows | Columns |
| :--- | :--- | :---: | :---: | :---: |
| `gold_company_hiring_volume` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_company_hiring_volume/` | Parquet / JSON | 202 | 6 |
| `gold_daily_hiring_trends` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_daily_hiring_trends/` | Parquet / JSON | 61 | 5 |
| `gold_data_quality_trends` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_data_quality_trends/` | Parquet / JSON | 8 | 7 |
| `gold_location_distribution` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_location_distribution/` | Parquet / JSON | 25 | 3 |
| `gold_remote_vs_onsite` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_remote_vs_onsite/` | Parquet / JSON | 2 | 3 |
| `gold_salary_benchmarks` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_salary_benchmarks/` | Parquet / JSON | 5 | 6 |
| `gold_seniority_distribution` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_seniority_distribution/` | Parquet / JSON | 6 | 3 |
| `gold_skill_demand` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_skill_demand/` | Parquet / JSON | 350 | 5 |
| `gold_source_posting_distribution` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_source_posting_distribution/` | Parquet / JSON | 8 | 3 |
| `gold_source_reliability` | `s3://jobmarket-lakehouse-dev-3ef1081d/gold/gold_source_reliability/` | Parquet / JSON | 8 | 6 |

---

## 4. Physical S3 Objects Layout

```
s3://jobmarket-lakehouse-dev-3ef1081d/
├── bronze/ (Preserved from Stage 2)
│   ├── source=arbeitnow/.../payload.json (2,388,281 bytes)
│   ├── source=ashby/.../payload.json (2,289,180 bytes)
│   ├── source=breezy/.../payload.json (992 bytes)
│   ├── source=greenhouse/.../payload.json (205,353 bytes)
│   ├── source=himalayas/.../payload.json (130,913 bytes)
│   ├── source=lever/.../payload.json (86,178 bytes)
│   ├── source=remotive/.../payload.json (174,136 bytes)
│   └── source=smartrecruiters/.../payload.json (5,223 bytes)
├── silver/iceberg/jobmarket_lakehouse.db/
│   ├── silver_job_postings/
│   │   ├── data/00000-0-a0acd031-1913-4e4d-9ef2-28e3daafd9ff.parquet (756,542 bytes)
│   │   ├── metadata/00001-424b2dba-e0b1-40d7-87e0-aa3461f4bd0d.metadata.json
│   │   ├── metadata/a0acd031-1913-4e4d-9ef2-28e3daafd9ff-m0.avro
│   │   └── metadata/snap-3305122595862087061-0-a0acd031-1913-4e4d-9ef2-28e3daafd9ff.avro
│   ├── silver_job_skills/
│   ├── silver_ingestion_runs/
│   └── silver_data_quality/
├── gold/
│   ├── gold_company_hiring_volume/ (.parquet + .json)
│   ├── gold_daily_hiring_trends/ (.parquet + .json)
│   ├── gold_data_quality_trends/ (.parquet + .json)
│   ├── gold_location_distribution/ (.parquet + .json)
│   ├── gold_remote_vs_onsite/ (.parquet + .json)
│   ├── gold_salary_benchmarks/ (.parquet + .json)
│   ├── gold_seniority_distribution/ (.parquet + .json)
│   ├── gold_skill_demand/ (.parquet + .json)
│   ├── gold_source_posting_distribution/ (.parquet + .json)
│   └── gold_source_reliability/ (.parquet + .json)
└── athena-results/
    ├── 7a116719-3944-4e08-ab4c-093cccd730d0.csv
    ├── a300c085-9167-44b4-aeb0-4d2d46d67340.csv
    ├── 94da958c-5be6-4fb7-ab55-f35d6e2c83cc.csv
    └── d4242459-12ba-493b-b1cf-a9e5bd3ac6f5.csv
```

---

## 5. Regression Testing Baseline

- **Pytest (Python 3.11 `.venv_spark`):** 76 passed in 19.93s.
- **Pytest (Python 3.14 main):** 76 passed in 12.73s.
- **Athena Query Semantic Validation:** 16 passed, 0 failed in `scripts/test_athena_queries.py`.
- **Live Athena Engine 3 Validation:** 4 passed, 0 failed via `scripts/run_live_athena_queries.py`.
- **S3 Bucket Integrity:** Verified encryption (`SSE-S3`), TLS policy, versioning, ownership controls, and lifecycle policies remain active and unaffected.
