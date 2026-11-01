# JobMarket Lakehouse — Stage 3.1: AWS FinOps & Cost Audit

**Environment:** AWS `us-east-1` | **Profile:** `jobmarket` | **User:** `jobmarket-dev` (`arn:aws:iam::163362******:user/jobmarket-dev`)  
**Date:** November 1, 2026 | **Author:** Senior FinOps & Cloud Infrastructure Architect  

---

## 1. Executive Summary

A comprehensive FinOps audit of the JobMarket Lakehouse architecture confirms that **idle operating costs remain at virtually $0.00/month** (~$0.00012). Compute operations (PySpark transformations and Iceberg table packaging) are performed locally/serverless, preventing the launch of expensive cloud compute clusters, crawlers, or scheduled ETL jobs.

All active resources are safeguarded by strict FinOps guardrails, including per-query data scan limits, S3 lifecycle expiration rules, and Iceberg metadata optimization.

---

## 2. Inventory of AWS Resources & Monthly Cost Breakdown

| AWS Service | Resource Name / Identifier | Quantity / Volume | Unit Pricing | Monthly Idle Cost |
| :--- | :--- | :---: | :---: | :---: |
| **Amazon S3** | `jobmarket-lakehouse-dev-3ef1081d` | ~5.3 MB | $0.023 / GB-month | **$0.00012** |
| **AWS Glue** | Catalog Database `jobmarket_lakehouse` | 1 DB, 14 Tables | Free tier (< 1M objects) | **$0.00000** |
| **Amazon Athena** | Workgroup `jobmarket_analytics` | Engine 3 (Serverless) | $5.00 / TB scanned | **$0.00000** |
| **AWS IAM** | User `jobmarket-dev` | 1 Identity | Free tier | **$0.00000** |
| **Compute (EC2/Glue Spark)** | None provisioned | 0 vCPU / 0 DPU | N/A | **$0.00000** |
| **Total Estimated Monthly Idle Cost** | — | — | — | **~$0.00** |

---

## 3. FinOps Guardrails & Protection Mechanisms

### 1. Athena WorkGroup Per-Query Scan Cutoff
- **Configured Limit:** `bytes_scanned_cutoff_per_query = 1073741824` (exactly 1 GB).
- **Financial Protection:** Even in the worst-case scenario of an unpartitioned table scan across large datasets, Athena automatically terminates execution if scanned bytes exceed 1 GB, capping the maximum cost of any single query at **$0.004768** (< 0.5 cents).

### 2. Apache Iceberg Metadata Pruning
- Queries targeting Apache Iceberg tables (such as `SELECT COUNT(*) FROM silver_job_postings`) evaluate table statistics and snapshot manifests directly from Iceberg metadata JSON/Avro files.
- **Bytes Scanned in Athena:** **0 bytes**.
- Queries that read only metadata execute with zero data transfer, avoiding unnecessary scan charges.

### 3. S3 Storage Lifecycle Policies
The S3 bucket enforces automated lifecycle rules defined in Terraform:
- **Incomplete Multipart Uploads:** Automatically aborted and purged after **7 days**, preventing orphan part charges.
- **Non-Current Object Versions:** Expire and permanently delete after **30 days**, keeping versioning storage overhead minimal.
- **SSE-S3 Encryption:** Uses native Amazon S3-managed keys, eliminating AWS KMS per-request API call costs.

---

## 4. Query Execution Cost Projections

Athena charges $5.00 per TB ($0.000004768 per MB) of data scanned, with a minimum billable charge of 10 MB per query:

| Query Type | Typical Bytes Scanned | Athena Billable Data | Cost per Execution |
| :--- | :---: | :---: | :---: |
| **Iceberg Metadata Count** | 0 bytes | 10 MB (minimum) | **$0.000048** |
| **Silver Columnar Scan (ZSTD)** | 15 KB – 80 KB | 10 MB (minimum) | **$0.000048** |
| **Gold Mart Analytical Scan** | 2 KB – 10 KB | 10 MB (minimum) | **$0.000048** |
| **Complete 14-Table Health Check** | ~350 KB | 140 MB | **$0.000668** |
| **Full 16-Query Analytical Suite** | ~800 KB | 160 MB | **$0.000763** |

---

## 5. Cost Audit Conclusion

The JobMarket Lakehouse architecture adheres strictly to AWS Well-Architected Cost Optimization principles:
1. Zero idle compute infrastructure.
2. Micro-penny query execution costs protected by hardware scan cutoffs.
3. No automatic recurring or background billable services.

