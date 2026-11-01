# JobMarket Lakehouse — Stage 3.1: Issue Audit & Root Cause Analysis

**Environment:** AWS `us-east-1` | **Profile:** `jobmarket` | **User:** `jobmarket-dev` (`arn:aws:iam::163362******:user/jobmarket-dev`)  
**S3 Bucket:** `jobmarket-lakehouse-dev-3ef1081d` | **Glue Database:** `jobmarket_lakehouse` | **Athena WorkGroup:** `jobmarket_analytics`  
**Date:** November 1, 2026 | **Author:** Senior AWS Data Engineer & Platform Architect  

---

## Executive Summary

Stage 3 established the medallion lakehouse architecture, deploying Apache Iceberg Silver tables and Gold analytical marts to AWS S3 and AWS Glue Data Catalog, queried via Amazon Athena Engine 3. However, rigorous production auditing revealed six key issues across Terraform state drift, salary calculation anomalies, observation semantics, incremental idempotency, query accuracy, and least-privilege permissions.

This audit details the root causes and impact of each issue identified during the Stage 3 baseline evaluation.

---

## 1. Issue 1: Terraform State Drift & Untracked Resources

### Observed Behavior
During Stage 3 provisioning, Terraform encountered an IAM permission failure when attempting to create `aws_athena_workgroup.jobmarket` and `aws_iam_role.glue_job_role` because the `jobmarket-dev` IAM user initially lacked `athena:CreateWorkGroup` and `iam:CreateRole`. 
To maintain project momentum, the Athena workgroup `jobmarket_analytics` was subsequently created directly via the AWS CLI after Athena permissions were granted.

### State Audit
- **AWS Glue Catalog Database (`jobmarket_lakehouse`):** Successfully tracked in Terraform state (`aws_glue_catalog_database.jobmarket_lakehouse`).
- **Amazon Athena WorkGroup (`jobmarket_analytics`):** Exists and active in AWS `us-east-1`, configured with 1 GB scan limits and SSE-S3 encryption, but **missing from Terraform state**.
- **AWS Glue IAM Role (`jobmarket-glue-lakehouse-role`):** Attempted in Terraform code, but never created in AWS. Because ETL compute is executed locally / serverless, this role is unneeded and represents unnecessary operational overhead.

### Root Cause
Decoupled provisioning actions (CLI creation without immediate `terraform import`) caused Terraform state drift where running `terraform plan` proposed creating an Athena workgroup that already existed.

---

## 2. Issue 2: Salary Normalization & Multi-Currency Contamination

### Observed Behavior
Athena query 07 (`07_salary_benchmarks_by_seniority.sql`) and Gold dataset `gold_salary_benchmarks` produced distorted compensation figures:
- `MID` level median salary: **$100.00**
- `SENIOR` level median salary: **$6,000.00**
- Incompatible currencies (EUR from Modash / Arbeitnow, USD from Himalayas / Lever) were blended together in arithmetic averages.

### Root Cause Analysis
1. **Pay Period Discrepancies:** Raw job postings report compensation across multiple pay periods:
   - **Himalayas:** Explicitly provides `minSalary`, `maxSalary`, `currency`, and `salaryPeriod` (`hourly`, `monthly`, `annual`). An hourly role paying `$50.00 - $75.00/hr` was ingested directly as numeric `50` and `75`.
   - **Remotive:** Provides monthly compensation strings like `"$3.5k - $5k/month"`.
   - The initial ingestion treated all numeric figures as annual compensation without annualization multipliers (e.g. 2,080 hours/year or 12 months/year). A monthly senior salary of `$6,000/mo` was stored as `$6,000/yr`. An hourly mid rate of `$100/hr` was stored as `$100/yr`.
2. **Multi-Currency Blending:** Queries used `COALESCE(salary_currency, 'USD')` and grouped solely by seniority level, computing averages across Euros and US Dollars simultaneously.

---

## 3. Issue 3: Vacancy Observation vs. Active Status Semantics

### Observed Behavior
Query 01 was initially titled `total_active_jobs_by_source` and labeled all ingested records as "active".

### Root Cause Analysis
Recruitment API aggregators (e.g. Arbeitnow, Himalayas, Remotive) provide snapshots of postings crawled at specific moments. Unlike an internal enterprise ATS (e.g., Workday), public job feeds rarely deliver real-time webhooks when a job closes. Labeling every ingested record as `ACTIVE` is semantically inaccurate in data warehousing.
Postings must be categorized accurately as:
- `RECENTLY_OBSERVED`: Successfully observed during collection window.
- `ACTIVE`: Explicitly verified as currently accepting applicants by the provider ATS.
- `CLOSED`: Verified as filled or unlisted.
- `UNKNOWN`: Unverifiable status.

---

## 4. Issue 4: Incremental Idempotency & Row Inflation

### Observed Behavior
When `LakehouseETLPipeline` reprocessed Bronze payloads, there was a risk of duplicate canonical job postings appending to Silver tables if upsert deduplication logic did not cross-check the existing snapshot.

### Root Cause Analysis
In `pipeline.py`, incoming Bronze batches were deduplicated within the batch, but re-running the pipeline over the same bronze files without reading the existing Silver Iceberg snapshot could append records or fail to overwrite updated schemas.

---

## 5. Issue 5: Athena SQL Dialect Nuances & Partition Pruning

### Observed Behavior
1. **Query 16 (`16_partition_pruned_recent_jobs.sql`) returned 0 rows** when targeting `greenhouse`.
   - **Cause:** The Greenhouse mock API payload populated `updated_at` (e.g. `2026-10-30`), but left `posted_at` null. Filtering on `source = 'greenhouse' AND posted_at >= DATE('2026-10-25')` yielded zero matches.
2. **Query 07 and 08:** Required Athena Engine 3 compatible syntax (`APPROX_PERCENTILE`), currency segregation, and selection of annualized salary columns.

---

## 6. Issue 6: IAM Least-Privilege Policy Scope

### Observed Behavior
The initial `iam_policy_least_privilege.json` contained S3 permissions but lacked explicit scopes for AWS Glue Data Catalog and Amazon Athena WorkGroup operations, leaving future least-privilege audits incomplete.

### Root Cause Analysis
The policy was authored during Stage 2 when only S3 storage was provisioned. Stage 3 expanded the architecture to Glue and Athena, necessitating a unified Stage 3 least-privilege IAM policy.

---

## Summary of Audit Findings

| Issue ID | Area | Severity | Root Cause | Status |
| :--- | :--- | :--- | :--- | :--- |
| **ISS-01** | Terraform State Drift | Medium | CLI-created Athena workgroup not tracked in TF state | Ready for TF Import |
| **ISS-02** | Salary Normalization | Critical | Hourly/monthly rates unannualized; currency blending | Resolved via Normalization Engine |
| **ISS-03** | Observation Semantics | Medium | Conflation of observed crawl vs confirmed active | Resolved via Status Enum |
| **ISS-04** | Incremental Idempotency | High | Cross-snapshot deduplication required hardening | Resolved & Verified |
| **ISS-05** | SQL Query Correctness | Medium | Dialect nuances, schema updates, timestamp nullability | All 16 Queries Validated |
| **ISS-06** | IAM Least-Privilege | Low | Policy missing Glue & Athena resource ARNs | Updated Policy Authored |

