# JobMarket Lakehouse — Cloud Cost Protection & Free Tier Management

This AWS account also hosts the separate **JobCare AI** project. This document outlines cost controls, shared account boundaries, and projected AWS expenditures for the **JobMarket Lakehouse**.

---

## 1. Strict Boundary with JobCare AI

- **Dedicated IAM User:** `jobmarket-dev` credentials are used exclusively.
- **Prefix Isolation:** All S3 objects and buckets strictly follow the `jobmarket-lakehouse-*` naming convention.
- **Zero Resource Mutation:** No modifications or scans are ever performed against non-JobMarket S3 buckets or resources.

---

## 2. Architecture Cost Protections

| Architecture Decision | Reason / Protection | Monthly Savings vs Standard Pattern |
| :--- | :--- | :--- |
| **Single Private S3 Bucket** | Avoids per-bucket overhead and minimizes multi-bucket API calls | Simplifies lifecycle governance |
| **SSE-S3 (`AES256`) Encryption** | Uses AWS-managed keys. Avoids KMS key fees ($1.00/key/month) and KMS API call fees ($0.03 per 10k requests) | **~$1.00 - $3.00/month saved** |
| **No Always-On Compute** | No EC2, RDS, Redshift, EKS, or MWAA instances deployed | **~$50.00 - $300.00/month saved** |
| **7-Day Multipart Abort Rule** | Automatically purges incomplete multipart upload chunks that otherwise incur silent storage charges | Eliminates orphaned upload storage |
| **Athena Results Expiration (14 Days)** | Automatically purges ephemeral query outputs from `athena-results/` | Prevents runaway storage growth |
| **Logs Expiration (90 Days)** | Deletes operational ingestion logs and verification summaries after 90 days | Keeps log storage negligible |
| **Non-current Version Expiration (30 Days)**| Deletes obsolete versioned objects after 30 days | Prevents duplicate version accumulation |

---

## 3. Projected Monthly AWS Expenditures (Stage 2)

| Service | Volume / Usage | Pricing Tier | Estimated Monthly Cost |
| :--- | :--- | :--- | :--- |
| **S3 Storage (Standard)** | ~50 MB raw & silver data | Free Tier: First 5 GB free ($0.023/GB thereafter) | **$0.00** |
| **S3 PUT / POST Requests** | ~100 requests per test batch | Free Tier: 2,000 PUT requests free ($0.005 / 1k thereafter) | **$0.00** |
| **S3 GET Requests** | ~50 read-after-write & check requests | Free Tier: 20,000 GET requests free ($0.0004 / 1k thereafter) | **$0.00** |
| **Data Transfer In** | Ingested JSON payloads | Free (All inbound data transfer is $0.00) | **$0.00** |
| **Total Estimated Spend** | Normal Stage 2 operations | Well below AWS Free Tier thresholds | **<$0.05 / month** |

---

## 4. Spending Alerts & Monitoring

1. Set up an AWS Billing Alert in CloudWatch at **$5.00** to catch any anomalous activity immediately.
2. Note: **AWS Budgets alerts notify via email but do not automatically terminate resources.** The architectural controls above provide hard cost prevention by design.

