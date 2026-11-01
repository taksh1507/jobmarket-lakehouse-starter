# JobMarket Lakehouse — AWS Environment Setup Guide

This guide details the AWS account configuration, IAM least-privilege policies, and Terraform workflow for the **JobMarket Lakehouse** data platform.

---

## 1. AWS Profile & Identity Configuration

The platform uses a dedicated named profile (`jobmarket`) pointing to `us-east-1`.

### Verification Commands (Windows PowerShell)

```powershell
# Verify caller identity
aws sts get-caller-identity --profile jobmarket

# Expected output:
# {
#     "UserId": "AIDASMCJFZRVGQQLID***",
#     "Account": "***",
#     "Arn": "arn:aws:iam::***:user/jobmarket-dev"
# }

# Verify configured region
aws configure get region --profile jobmarket
# Expected: us-east-1
```

---

## 2. Least-Privilege IAM Policy

To ensure security isolation in a shared AWS account (specifically alongside JobCare AI), the IAM user `jobmarket-dev` requires access restricted strictly to JobMarket Lakehouse resources (`jobmarket-lakehouse-*`).

The formal policy is defined in [`infrastructure/terraform/iam_policy_least_privilege.json`](../infrastructure/terraform/iam_policy_least_privilege.json):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowBucketManagement",
      "Effect": "Allow",
      "Action": [
        "s3:CreateBucket",
        "s3:DeleteBucket",
        "s3:GetBucketLocation",
        "s3:GetBucketAcl",
        "s3:GetBucketVersioning",
        "s3:PutBucketVersioning",
        "s3:GetBucketOwnershipControls",
        "s3:PutBucketOwnershipControls",
        "s3:GetBucketPublicAccessBlock",
        "s3:PutBucketPublicAccessBlock",
        "s3:GetEncryptionConfiguration",
        "s3:PutEncryptionConfiguration",
        "s3:GetLifecycleConfiguration",
        "s3:PutLifecycleConfiguration",
        "s3:GetBucketPolicy",
        "s3:PutBucketPolicy",
        "s3:DeleteBucketPolicy",
        "s3:GetBucketTagging",
        "s3:PutBucketTagging",
        "s3:ListBucket",
        "s3:ListBucketMultipartUploads"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-*"
    },
    {
      "Sid": "AllowObjectOperations",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject",
        "s3:GetObjectVersion",
        "s3:PutObjectTagging",
        "s3:GetObjectTagging",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-*/*"
    },
    {
      "Sid": "AllowGlobalListBuckets",
      "Effect": "Allow",
      "Action": [
        "s3:ListAllMyBuckets"
      ],
      "Resource": "*"
    }
  ]
}
```

---

## 3. Terraform Infrastructure Deployment

The Terraform module provisions a secure, private S3 data lake bucket with SSE-S3 encryption and lifecycle rules.

### Workflow

```powershell
cd infrastructure\terraform

# 1. Initialize providers
terraform init

# 2. Check formatting
terraform fmt -check

# 3. Validate syntax
terraform validate

# 4. Generate plan
terraform plan

# 5. Apply (requires user approval)
terraform apply
```

### Outputs
- `lakehouse_bucket_name`: Name of the created S3 bucket (e.g. `jobmarket-lakehouse-dev-a1b2c3d4`).
- `aws_region`: `us-east-1`.
- `lakehouse_prefixes`: Configured prefixes (`bronze/`, `silver/`, `gold/`, `manifests/`, etc.).

---

## 4. Troubleshooting

| Symptom | Cause | Resolution |
| :--- | :--- | :--- |
| `NoSuchBucket` on storage-check | Bucket has not been created yet | Run `terraform plan` and `terraform apply` after approval |
| `AccessDenied` on S3 upload | IAM user lacks `s3:PutObject` on bucket | Verify policy grants permissions on `arn:aws:s3:::<bucket>/*` |
| `ProfileNotFound: jobmarket` | Named profile is missing in `~/.aws/credentials` | Add `[jobmarket]` section in `~/.aws/credentials` |
| `InvalidRegion` | AWS region mismatch | Set `AWS_REGION=us-east-1` in `.env` or `--region us-east-1` |

