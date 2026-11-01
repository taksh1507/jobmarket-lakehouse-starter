# JobMarket Lakehouse — Stage 4.1: Cost Modeling & FinOps Analysis

**Project:** JobMarket Lakehouse  
**Author:** Senior FinOps & Cloud Infrastructure Architect  
**Date:** November 2, 2026  
**AWS Region:** `us-east-1`  

---

## 1. Executive Summary

A core requirement of JobMarket Lakehouse is maintaining production-grade engineering standards while keeping cloud infrastructure costs as close to **$0.00/month** as possible. 

This financial audit models the total cost of ownership (TCO) across four distinct orchestration architectures under realistic batch lakehouse workloads (1 run per day, ~500 to 1,000 postings ingested and processed per run).

---

## 2. Monthly Cost Comparison by Architecture

| Cost Component | Option 1: Managed Airflow (MWAA) | Option 2: Self-Hosted Airflow (EC2) | Option 3: Step Functions + Fargate | Option 4: GitHub Actions (Selected) |
| :--- | :---: | :---: | :---: | :---: |
| **Scheduler Base Fee** | $355.20 (`mw1.small` @ $0.49/hr) | $0.00 | $0.00 | **$0.00** |
| **Compute / Worker Host** | Included in MWAA | $29.78 (`t3.medium` @ $0.0416/hr) | $0.00 (Serverless) | **$0.00** (GitHub Free Runner) |
| **NAT Gateway** | $32.40 (Required for MWAA VPC) | $32.40 (Private subnet outbound) | $0.00 (Public subnet w/ IGW) | **$0.00** |
| **EBS Storage** | $2.00 (20 GB gp3) | $2.00 (20 GB gp3) | $0.00 | **$0.00** |
| **Orchestrator Execution** | $0.00 | $0.00 | $0.02 (Step Functions transitions) | **$0.00** (90 mins/mo < 2k limit) |
| **Batch Task Compute** | Included in MWAA | On EC2 host | $0.14 (Fargate 2 vCPU 3m/day) | **$0.00** (Included in runner) |
| **Amazon S3 Storage (~10 MB)** | $0.0002 | $0.0002 | $0.0002 | **$0.0002** |
| **AWS Glue Catalog (14 Tables)** | $0.00 (Free Tier) | $0.00 (Free Tier) | $0.00 (Free Tier) | **$0.00 (Free Tier)** |
| **Amazon Athena Scans** | $0.02 (Daily validation) | $0.02 (Daily validation) | $0.02 (Daily validation) | **$0.02 (Daily validation)** |
| **Total Estimated Monthly Cost** | **$389.62 / mo** | **$64.20 / mo** | **$0.18 / mo** | **~$0.02 / mo** |

---

## 3. Detailed Component Breakdown

### Option 1: Amazon MWAA (Managed Workflows for Apache Airflow)
- **Base Environment:** Smallest MWAA instance (`mw1.small`) costs $0.49/hour:
  $$730 \text{ hours/month} \times \$0.49 = \$357.70 / \text{month}$$
- **VPC & Networking:** MWAA requires at least 2 private subnets with a NAT Gateway ($0.045/hour + data processing = ~$32.85/month).
- **FinOps Verdict:** **Prohibitive.** Charging ~$390/month for a pipeline that runs for only 3 minutes per day results in an effective compute cost of **$4.33 per execution minute**, with 99.8% of spend wasted on idle resources.

### Option 2: Self-Hosted Airflow on EC2
- **Compute Instance:** A `t3.medium` (2 vCPU, 4 GB RAM) costs $0.0416/hour = **$30.37/month**.
- **Storage:** 20 GB gp3 EBS root volume = **$1.60/month**.
- **VPC NAT Gateway:** $32.40/month.
- **FinOps Verdict:** **Inefficient.** ~$64/month still represents unnecessary always-on overhead.

### Option 3: AWS Step Functions + ECS Fargate On-Demand
- **Step Functions:** Free tier covers 4,000 state transitions/month. 30 runs × 8 stages = 240 transitions/month = **$0.00**.
- **ECS Fargate (2 vCPU, 4 GB RAM):** 3 minutes/day = 90 minutes/month = 1.5 hours:
  $$1.5 \times (2 \times \$0.04048 + 4 \times \$0.004445) = 1.5 \times \$0.09874 = \$0.148 / \text{month}$$
- **FinOps Verdict:** Highly competitive serverless alternative ($0.15/month). Ideal candidate for cloud-native evolution when the client desires zero external dependencies.

### Option 4: GitHub Actions Scheduled Workflows (Selected)
- **Runner Allocation:** GitHub provides **2,000 free runner minutes per month** for standard Linux runners.
- **Usage Projection:**
  - 1 daily automated pipeline run: ~3 minutes = 90 minutes/month.
  - 5 developer CI test runs/day: ~2 minutes = 300 minutes/month.
  - Total Monthly Runner Usage: **390 minutes** (19.5% of free tier).
  - Monthly Runner Charge: **$0.00**.
- **AWS Infrastructure Spend:**
  - Amazon S3 storage (5.3 MB): **$0.00012/month**.
  - AWS Glue Data Catalog (14 tables, < 1,000 requests/month): **$0.00** (Free Tier covers up to 1,000,000 objects and requests).
  - Amazon Athena scans (14 table count checks + analytical queries): **$0.020/month**.
- **Total Projected AWS Spend:** **$0.02/month** (Two cents per month).

---

## 4. FinOps Guardrails Implemented in Stage 4

1. **Hardware-Enforced Query Cutoff:** Athena Workgroup `jobmarket_analytics` enforces a **1 GB per-query scan limit** (`bytes_scanned_cutoff_per_query = 1073741824`), capping maximum single-query scan costs at **$0.004768**.
2. **Iceberg Metadata Count Optimization:** Table health checks read directly from snapshot metadata files, scanning **0 bytes** of data.
3. **Automated S3 Lifecycle Cleanup:** Incomplete multipart uploads are aborted after **7 days**; non-current object versions expire after **30 days**.
4. **Dry-Run Safety:** The `--dry-run` CLI flag guarantees zero S3 uploads, zero Glue mutations, and zero Athena queries, enabling free local testing and CI pipeline validation.

