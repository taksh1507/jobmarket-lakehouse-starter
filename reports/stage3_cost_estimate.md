# JobMarket Lakehouse — Stage 3 FinOps & AWS Cost Estimate Report

**Date:** 2026-11-01  
**Project:** JobMarket Lakehouse (Stage 3: PySpark, Iceberg, Glue, Athena)  
**Cost Model:** Serverless On-Demand + FinOps Guardrails  
**Shared Budget Context:** Cost-sensitive co-existence with JobCare AI  

---

## 1. Executive Summary

Stage 3 architecture is engineered for **near-zero cost operation** (<$0.25 / month) by leveraging local PySpark execution for development, avoiding always-on resources, eliminating Glue crawlers, enforcing hard scan limits on Athena, and utilizing automatic S3 lifecycle expirations.

---

## 2. Component Cost Breakdown

| AWS Service | Architectural Choice & FinOps Guardrail | Pricing Unit | Expected Usage in Dev | Estimated Monthly Cost |
| :--- | :--- | :--- | :--- | :--- |
| **AWS Glue Data Catalog** | Schema storage only; no crawlers. Explicit Iceberg metadata registration. | First 1M objects & requests free | ~50 table/partition requests | **$0.00** |
| **AWS Glue Spark Jobs** | On-demand execution only (no standing endpoints or streaming). | $0.44 per DPU-hour (1-min billing) | 0 always-on (local Spark used for dev) | **$0.00 - $0.05** |
| **AWS Glue Crawlers** | **DELIBERATELY EXCLUDED.** Crawlers charge 10-minute minimums per run ($0.07+ per crawl). | $0.44 per DPU-hour | 0 runs | **$0.00** |
| **Amazon Athena** | Serverless SQL queries with **10 GB scan cutoff** in `jobmarket_analytics` workgroup. | $5.00 per TB scanned ($0.005 / GB) | ~100 MB scanned across all tests | **<$0.01** |
| **Amazon S3 Storage** | Parquet columnar storage with ZSTD compression; Bronze, Silver, Gold layers. | $0.023 / GB / month | ~10 MB total stored | **<$0.01** |
| **Amazon S3 Operations** | PUT/GET requests with Hive partition pruning. | $0.005 per 1,000 PUTs | ~500 operations | **<$0.01** |
| **Amazon S3 Lifecycle** | Auto-expires Athena query results (14d) and ephemeral logs (90d). | Free | Continuous automated cleanup | **$0.00** |
| **Amazon CloudWatch** | Workgroup query metric logging. | Free tier: 5GB ingestion free | <10 MB metrics | **$0.00** |
| **TOTAL ESTIMATED MONTHLY COST** | - | - | - | **<$0.10 - $0.25 / month** |

---

## 3. FinOps Architectural Decisions

### 3.1 Why AWS Glue Crawlers Were Excluded
Glue Crawlers are frequently misapplied in early-stage data lakes, causing unexpected background expenses:
- Crawlers cost a minimum of 2 DPUs ($0.88/hour) with a 10-minute charge minimum ($0.15 per execution).
- Running a crawler hourly costs **$108+ per month** on an otherwise idle lakehouse.
- **Architectural Solution:** Apache Iceberg maintains its own schema and snapshot metadata in `metadata.json` and manifest files. We register tables explicitly using standard Athena DDL (`CREATE TABLE ... USING iceberg`), completely bypassing the need for crawlers.

### 3.2 Athena Workgroup Scan Limit Protection
- Under the default Athena workgroup, an accidental query without partition filters scanning a large historical table can consume unexpected budget.
- The dedicated `jobmarket_analytics` workgroup enforces:
  ```hcl
  bytes_scanned_cutoff_per_query = 10737418240 # 10 GB limit per query
  ```
- Any query attempting to scan more than 10 GB ($0.05) is automatically aborted before execution.

### 3.3 Partition Pruning & Columnar Compression
- Data is stored in Apache Parquet format using ZSTD compression.
- Athena only scans the columns requested in the query. For example, querying `SELECT skill_name, COUNT(*) FROM silver_job_skills GROUP BY 1` scans only the `skill_name` column (~30 KB), reducing scan costs by 95% compared to raw JSON scans.

---

## 4. Verification & Budget Compliance

All Stage 3 local verification was executed using the local PySpark 3.5.1 and Amazon Corretto 17 environment, incurring **$0.00 in cloud compute charges**. Cloud deployment of Glue Catalog and Athena workgroup will incur zero standing charges.

