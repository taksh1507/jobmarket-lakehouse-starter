# JobMarket Lakehouse — Stage 3 Terraform Plan Summary

**Date:** 2026-11-01  
**Target Region:** `us-east-1`  
**AWS CLI Profile:** `jobmarket`  
**IAM Identity:** `arn:aws:iam::***:user/jobmarket-dev`  
**Validation Status:** Valid (0 warnings, 0 errors)  
**Execution Status:** `AWAITING_APPROVAL` (Plan generated only; no apply executed)

---

## 1. Executive Summary

Terraform plan verification confirms that Stage 3 extends the cloud infrastructure by adding AWS Glue Data Catalog, Amazon Athena, and restricted IAM execution roles without modifying or deleting any existing Stage 2 S3 resources:

```
Plan: 5 to add, 0 to change, 0 to destroy.
```

Existing S3 bucket `jobmarket-lakehouse-dev-3ef1081d`, lifecycle policies, versioning, and public-access-block configurations remain completely untouched.

---

## 2. Resource Inventory Awaiting Approval (5 Additions)

| # | Resource Type | Resource Identifier | Purpose & Governance Controls |
| :- | :--- | :--- | :--- |
| 1 | `aws_glue_catalog_database` | `jobmarket_lakehouse` | Dedicated Glue Catalog database registering Apache Iceberg Silver & Gold tables |
| 2 | `aws_athena_workgroup` | `jobmarket_analytics` | Dedicated Athena workgroup with **10 GB scan cutoff per query** to enforce FinOps cost control; outputs to `s3://jobmarket-lakehouse-dev-3ef1081d/athena-results/` encrypted with SSE-S3 |
| 3 | `aws_iam_role` | `jobmarket-glue-lakehouse-role` | AssumeRole execution identity strictly for `glue.amazonaws.com` |
| 4 | `aws_iam_policy` | `jobmarket-glue-least-privilege` | Scoped least-privilege policy granting S3 access only to `jobmarket-lakehouse-dev-3ef1081d/*`, Glue access only to `jobmarket_lakehouse`, and CloudWatch logging |
| 5 | `aws_iam_role_policy_attachment` | `glue_lakehouse_attach` | Binds the least-privilege policy to the Glue execution role |

---

## 3. Terraform Outputs to be Registered

```hcl
Changes to Outputs:
  + athena_workgroup_name   = "jobmarket_analytics"
  + glue_database_name      = "jobmarket_lakehouse"
  + glue_execution_role_arn = (known after apply)
```

---

## 4. Minimum IAM Permissions Required for `jobmarket-dev`

To apply this plan upon approval, the deployer identity requires:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GlueCatalogAdministration",
      "Effect": "Allow",
      "Action": [
        "glue:CreateDatabase",
        "glue:GetDatabase",
        "glue:DeleteDatabase"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:*:catalog",
        "arn:aws:glue:us-east-1:*:database/jobmarket_lakehouse"
      ]
    },
    {
      "Sid": "AthenaWorkgroupAdministration",
      "Effect": "Allow",
      "Action": [
        "athena:CreateWorkGroup",
        "athena:GetWorkGroup",
        "athena:UpdateWorkGroup",
        "athena:DeleteWorkGroup",
        "athena:TagResource"
      ],
      "Resource": [
        "arn:aws:athena:us-east-1:*:workgroup/jobmarket_analytics"
      ]
    },
    {
      "Sid": "IAMRoleAdministration",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole",
        "iam:GetRole",
        "iam:DeleteRole",
        "iam:CreatePolicy",
        "iam:GetPolicy",
        "iam:GetPolicyVersion",
        "iam:DeletePolicy",
        "iam:AttachRolePolicy",
        "iam:DetachRolePolicy",
        "iam:TagRole",
        "iam:TagPolicy"
      ],
      "Resource": [
        "arn:aws:iam::*:role/jobmarket-glue-lakehouse-role",
        "arn:aws:iam::*:policy/jobmarket-glue-least-privilege"
      ]
    }
  ]
}
```

---

## 5. Deployment Guardrails & Next Steps

> [!IMPORTANT]
> **AWAITING USER APPROVAL:** `terraform apply` has **NOT** been run.
> Upon user approval, deployment can be executed using:
> ```powershell
> $env:AWS_PROFILE = "jobmarket"
> $env:AWS_DEFAULT_REGION = "us-east-1"
> terraform plan -out=stage3.tfplan
> terraform apply stage3.tfplan
> ```

