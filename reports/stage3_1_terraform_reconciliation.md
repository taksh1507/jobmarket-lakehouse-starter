# JobMarket Lakehouse — Stage 3.1: Terraform Drift & Reconciliation Plan

**Environment:** AWS `us-east-1` | **Profile:** `jobmarket` | **User:** `jobmarket-dev` (`arn:aws:iam::163362******:user/jobmarket-dev`)  
**Date:** November 1, 2026 | **Author:** Senior AWS Data Engineer & Platform Architect  

---

## 1. Executive Summary

This report analyzes the infrastructure drift between the physical AWS environment and the local Terraform state file, documenting the remediation steps taken and presenting the exact command required to achieve perfect state synchronization (0 additions, 0 changes, 0 deletions).

> [!IMPORTANT]
> In strict accordance with platform governance, **neither `terraform apply` nor `terraform import` has been executed**. The reconciliation plan is documented below and held pending explicit user approval.

---

## 2. Baseline State Audit

Running `terraform state list` in `infrastructure/terraform` reveals 16 tracked resources:

```
aws_glue_catalog_database.jobmarket_lakehouse
aws_s3_bucket.lakehouse
aws_s3_bucket_lifecycle_configuration.lakehouse
aws_s3_bucket_ownership_controls.lakehouse
aws_s3_bucket_policy.lakehouse_tls_only
aws_s3_bucket_public_access_block.lakehouse
aws_s3_bucket_server_side_encryption_configuration.lakehouse
aws_s3_bucket_versioning.lakehouse
aws_s3_object.prefix_markers["athena-results/"]
aws_s3_object.prefix_markers["bronze/"]
aws_s3_object.prefix_markers["checkpoints/"]
aws_s3_object.prefix_markers["gold/"]
aws_s3_object.prefix_markers["logs/"]
aws_s3_object.prefix_markers["manifests/"]
aws_s3_object.prefix_markers["silver/"]
random_id.bucket_suffix
```

### Analysis of Drift
1. **AWS Glue Catalog Database (`jobmarket_lakehouse`):** Properly tracked in state (`id=163362******:jobmarket_lakehouse`).
2. **Amazon Athena WorkGroup (`jobmarket_analytics`):** Created via AWS CLI and fully operational in AWS, but **not tracked in Terraform state**. Running `terraform plan` attempts to create it as a new resource (`Plan: 1 to add`).
3. **AWS Glue IAM Execution Role & Policy:** Defined in Terraform code during Stage 3 but failed to create due to IAM permission boundaries. Because PySpark and Iceberg ETL run locally/serverless, scheduling billable AWS Glue Spark jobs is not required. Retaining these resources in Terraform introduced unnecessary drift.

---

## 3. Terraform Code Refactoring

The Terraform configuration was updated to eliminate unneeded resources and enable clean workgroup synchronization:

### 1. `variables.tf`
Added feature flag defaulting to `false`:
```hcl
variable "enable_glue_spark_role" {
  description = "Whether to provision the AWS Glue IAM execution role and policy (set to false for local/serverless compute)"
  type        = bool
  default     = false
}
```

### 2. `glue_athena.tf`
Added conditional counts:
```hcl
resource "aws_iam_role" "glue_job_role" {
  count = var.enable_glue_spark_role ? 1 : 0
  ...
}

resource "aws_iam_policy" "glue_lakehouse_policy" {
  count = var.enable_glue_spark_role ? 1 : 0
  ...
}

resource "aws_iam_role_policy_attachment" "glue_lakehouse_attach" {
  count = var.enable_glue_spark_role ? 1 : 0
  ...
}
```

### 3. `outputs.tf`
Handled conditional output gracefully:
```hcl
output "glue_execution_role_arn" {
  description = "The IAM execution role ARN for AWS Glue jobs (if enabled)"
  value       = var.enable_glue_spark_role ? aws_iam_role.glue_job_role[0].arn : null
}
```

---

## 4. Current Dry-Run Plan (`terraform plan`)

Running `terraform plan` with `enable_glue_spark_role = false` yields:

```
Terraform will perform the following actions:

  # aws_athena_workgroup.jobmarket will be created
  + resource "aws_athena_workgroup" "jobmarket" {
      + arn                                = (known after apply)
      + description                        = "Dedicated Athena workgroup for JobMarket Lakehouse with 1GB scan limits for FinOps protection"
      + name                               = "jobmarket_analytics"
      + state                              = "ENABLED"
      + configuration {
          + bytes_scanned_cutoff_per_query = 1073741824
          + enforce_workgroup_configuration = true
          + result_configuration {
              + output_location            = "s3://jobmarket-lakehouse-dev-3ef1081d/athena-results/"
              + encryption_configuration {
                  + encryption_option      = "SSE_S3"
                }
            }
        }
    }

Plan: 1 to add, 0 to change, 0 to destroy.
```

---

## 5. Proposed Reconciliation Command for Approval

Because the Athena workgroup `jobmarket_analytics` is already active in AWS, executing `terraform import` will map the live resource into state rather than attempting a duplicate creation:

```powershell
$env:AWS_PROFILE = "jobmarket"
$env:AWS_DEFAULT_REGION = "us-east-1"
Set-Location "infrastructure\terraform"

# Proposed import command (Awaiting explicit user approval):
& "C:\Users\dell\AppData\Local\Microsoft\WinGet\Packages\Hashicorp.Terraform_Microsoft.Winget.Source_8wekyb3d8bbwe\terraform.exe" import aws_athena_workgroup.jobmarket jobmarket_analytics
```

### Expected State Post-Import
- **Total Tracked Resources:** 17
- **Plan Outcome:** **0 to add, 0 to change, 0 to destroy** (100% synchronized)
- **AWS Infrastructure Impact:** $0 cost, 0 resource modifications.

