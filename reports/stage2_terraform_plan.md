# JobMarket Lakehouse — Stage 2 Terraform Plan Summary

**Generated:** 2026-11-01  
**Target Region:** `us-east-1`  
**AWS CLI Profile:** `jobmarket`  
**IAM Identity:** `arn:aws:iam::***:user/jobmarket-dev`  
**Validation Status:** Valid (0 warnings, 0 errors)  
**Execution Status:** `AWAITING_APPROVAL`

---

## 1. Executive Summary

Terraform validation and speculative execution plan confirmed:

```
Plan: 15 to add, 0 to change, 0 to destroy.
```

No resources will be created, modified, or destroyed until explicit user approval is granted.

---

## 2. Verified Resource Inventory (15 Additions)

| # | Resource Type | Resource Identifier | Purpose & Security Controls |
| :- | :--- | :--- | :--- |
| 1 | `random_id` | `bucket_suffix` | Generates 4-byte hex suffix for globally unique bucket naming |
| 2 | `aws_s3_bucket` | `lakehouse` | Dedicated, private data lakehouse bucket (`jobmarket-lakehouse-dev-<suffix>`) |
| 3 | `aws_s3_bucket_ownership_controls` | `lakehouse` | Enforces `BucketOwnerEnforced` (disables legacy S3 ACLs) |
| 4 | `aws_s3_bucket_public_access_block` | `lakehouse` | Blocks all public ACLs, policies, and bucket exposure (4/4 flags true) |
| 5 | `aws_s3_bucket_server_side_encryption_configuration` | `lakehouse` | Enforces default SSE-S3 (`AES256`) encryption ($0 KMS charges, bucket key omitted as unnecessary for SSE-S3) |
| 6 | `aws_s3_bucket_versioning` | `lakehouse` | Enables versioning for auditability, lineage, and accidental deletion protection |
| 7 | `aws_s3_bucket_lifecycle_configuration` | `lakehouse` | Cost-protective lifecycle management: <br>• Abort incomplete multipart uploads after 7 days<br>• Expire Athena query results after 14 days<br>• Expire ingestion logs after 90 days<br>• Expire non-current object versions after 30 days |
| 8 | `aws_s3_bucket_policy` | `lakehouse_tls_only` | Explicitly denies non-TLS traffic (`aws:SecureTransport == false`) |
| 9-15 | `aws_s3_object` | `prefix_markers[7]` | Creates directory markers for: <br>`bronze/`, `silver/`, `gold/`, `manifests/`, `checkpoints/`, `logs/`, `athena-results/` |

---

## 3. Cost & Spending Protection

- **Storage Class:** S3 Standard ($0.023/GB/month, first 5GB free under AWS Free Tier).
- **Encryption:** SSE-S3 (`AES256`) incurs **$0.00** KMS API or key charges.
- **Compute:** Zero always-on compute instances (no EC2, RDS, Redshift, NAT Gateway, EKS, or MWAA).
- **Lifecycle Expirations:** Automatically purges ephemeral logs and query results, preventing uncontrolled long-term accumulation.
- **Estimated Monthly Cost for Stage 2:** **<$0.05 / month** (well within Free Tier limits).

---

## 4. Minimum IAM Permissions Required

The minimum policy required for `jobmarket-dev` is defined in [`infrastructure/terraform/iam_policy_least_privilege.json`](../infrastructure/terraform/iam_policy_least_privilege.json), strictly constrained to `arn:aws:s3:::jobmarket-lakehouse-dev-*` and its objects.

---

> [!IMPORTANT]
> **AWAITING APPROVAL**: `terraform apply` has **NOT** been executed. In accordance with safety constraints, execution is paused waiting for user approval.
