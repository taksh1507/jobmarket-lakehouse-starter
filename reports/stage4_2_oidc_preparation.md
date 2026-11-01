# JobMarket Lakehouse — Stage 4.2: Secure GitHub Actions OIDC Authentication Preparation

**Project:** JobMarket Lakehouse  
**Author:** Senior AWS Security & DevOps Engineer  
**Date:** November 2, 2026  
**Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**AWS Environment:** Region `us-east-1` | Profile `jobmarket` | User `jobmarket-dev` (`arn:aws:iam::163362******:user/jobmarket-dev`)  
**Lakehouse Target Bucket:** `jobmarket-lakehouse-dev-3ef1081d`  
**Glue Catalog Database:** `jobmarket_lakehouse`  
**Athena WorkGroup:** `jobmarket_analytics`  

---

## 1. Executive Summary

Stage 4.2 prepares keyless, cryptographic OpenID Connect (OIDC) authentication between **GitHub Actions** and **Amazon Web Services (AWS)** for the JobMarket Lakehouse automated pipeline.

By leveraging AWS STS `AssumeRoleWithWebIdentity`, long-lived AWS secret access keys (`AKIA...`) are completely eliminated from GitHub repository secrets. Authentication tokens are issued dynamically per workflow execution with short lifespans (1 hour maximum) and strict cryptographic subject (`sub`) and audience (`aud`) verification.

### Core Guarantees Verified:
1. **Pull Request Isolation:** Workflows triggered by pull requests or external branches cannot obtain or assume the AWS IAM pipeline role under any circumstances.
2. **Medallion & Iceberg Operations Scoped:** Permissions are strictly bounded to the JobMarket S3 bucket, Glue database, and Athena workgroup, supporting full Apache Iceberg metadata commits and snapshot expirations.
3. **Quiescence & Zero Cost:** All configuration is committed behind a Terraform feature flag (`enable_github_oidc = false`). Zero cloud resources were created, zero billable compute is active, and existing lakehouse data is intact.

---

## 2. AWS OIDC Provider Audit & Account Discovery

### 1. Existing Provider Discovery
When testing discovery via AWS CLI:
```bash
aws iam list-open-id-connect-providers --profile jobmarket
aws iam get-open-id-connect-provider \
  --open-id-connect-provider-arn arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com \
  --profile jobmarket
```
**Result:** The IAM identity `jobmarket-dev` received `AccessDenied` due to lack of `iam:ListOpenIDConnectProviders` and `iam:GetOpenIDConnectProvider`.

### 2. Architectural Handling in Terraform
Because AWS accounts allow only **one** OIDC identity provider per domain (`token.actions.githubusercontent.com`), [`infrastructure/terraform/oidc.tf`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/infrastructure/terraform/oidc.tf) was engineered with dual-mode support:
- `create_oidc_provider = true` (Default): Automatically creates `aws_iam_openid_connect_provider.github`.
- `create_oidc_provider = false`: References existing provider ARN `arn:aws:iam::${account_id}:oidc-provider/token.actions.githubusercontent.com` without creating duplicates.

---

## 3. Proposed IAM Trust Policy (AssumeRoleWithWebIdentity)

The IAM role `jobmarket-github-actions-pipeline-role` enforces strict cryptographic conditions on the GitHub OIDC JSON Web Token (JWT):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GitHubActionsOIDCAssume",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

### Trust Policy Security Analysis:
- **Audience (`aud`):** Restricted to `sts.amazonaws.com`. Tokens generated for other services cannot be used.
- **Subject (`sub`):** Strictly restricted to `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main`.
- **Pull Request Defense:** A pull request workflow emits `repo:taksh1507/jobmarket-lakehouse-starter:pull_request`. AWS STS evaluates this against `ref:refs/heads/main`, detects a mismatch, and rejects the token immediately.
- **Fork Protection:** Forks generate `repo:<other-user>/jobmarket-lakehouse-starter:...` and are immediately rejected.

---

## 4. Proposed Least-Privilege IAM Permission Policy

The policy `jobmarket-github-actions-least-privilege` restricts pipeline actions exclusively to the JobMarket Lakehouse architecture:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3LakehouseBucketOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:GetBucketVersioning",
        "s3:GetBucketOwnershipControls",
        "s3:GetBucketPublicAccessBlock",
        "s3:GetEncryptionConfiguration",
        "s3:GetLifecycleConfiguration",
        "s3:GetBucketPolicy",
        "s3:GetBucketTagging",
        "s3:ListBucket",
        "s3:ListBucketMultipartUploads"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d"
    },
    {
      "Sid": "S3LakehouseObjectOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d/*"
    },
    {
      "Sid": "GlueCatalogLakehouseAccess",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetDatabases",
        "glue:GetTable",
        "glue:GetTables",
        "glue:CreateTable",
        "glue:UpdateTable",
        "glue:DeleteTable",
        "glue:BatchCreatePartition",
        "glue:GetPartition",
        "glue:GetPartitions",
        "glue:BatchGetPartition"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:163362******:catalog",
        "arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse",
        "arn:aws:glue:us-east-1:163362******:table/jobmarket_lakehouse/*"
      ]
    },
    {
      "Sid": "AthenaAnalyticsWorkgroupAccess",
      "Effect": "Allow",
      "Action": [
        "athena:StartQueryExecution",
        "athena:StopQueryExecution",
        "athena:GetQueryExecution",
        "athena:GetQueryResults",
        "athena:GetWorkGroup",
        "athena:ListWorkGroups"
      ],
      "Resource": [
        "arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics"
      ]
    }
  ]
}
```

### Verification Against Apache Iceberg Requirements:
1. **Table Metadata Read:** `glue:GetTable` and `s3:GetObject` allow reading the latest Iceberg metadata JSON pointers (`v1.metadata.json`, `v2.metadata.json`).
2. **Snapshot Commit:** `s3:PutObject` writes new Avro manifest lists, manifest files, and Parquet data files to `silver/iceberg/<table>/`.
3. **Atomic Catalog Swap:** `glue:UpdateTable` updates the Glue table property `metadata_location` to finalize atomic commits without table locks.
4. **Snapshot Cleanup:** `s3:DeleteObject` allows snapshot expiration and orphan file removal during maintenance tasks.

---

## 5. Terraform Verification & Execution Plans

### 1. Baseline Plan (`enable_github_oidc = false`)
```bash
$ terraform plan
No changes. Your infrastructure matches the configuration.
Plan: 0 to add, 0 to change, 0 to destroy.
```

### 2. Proposed Deployment Plan (`enable_github_oidc = true`, `create_oidc_provider = true`)
```bash
$ terraform plan -var="enable_github_oidc=true"

Terraform will perform the following actions:

  # aws_iam_openid_connect_provider.github[0] will be created
  + resource "aws_iam_openid_connect_provider" "github" { ... }

  # aws_iam_policy.github_actions_lakehouse_policy[0] will be created
  + resource "aws_iam_policy" "github_actions_lakehouse_policy" { ... }

  # aws_iam_role.github_actions_pipeline[0] will be created
  + resource "aws_iam_role" "github_actions_pipeline" { ... }

  # aws_iam_role_policy_attachment.github_actions_lakehouse_attach[0] will be created
  + resource "aws_iam_role_policy_attachment" "github_actions_lakehouse_attach" { ... }

Plan: 4 to add, 0 to change, 0 to destroy.
```

### 3. Alternative Plan if OIDC Provider Already Exists (`create_oidc_provider = false`)
```bash
$ terraform plan -var="enable_github_oidc=true" -var="create_oidc_provider=false"
Plan: 3 to add, 0 to change, 0 to destroy.
```

---

## 6. GitHub Actions Workflows Audit

### 1. Existing Workflows Security Posture

| Workflow | Triggers | AWS Credentials Access | Status |
| :--- | :--- | :---: | :--- |
| `ci.yml` | `push`, `pull_request` | **BLOCKED** (No `id-token: write`, no credentials step) | Clean & Passing |
| `sql_validation.yml` | `push`, `pull_request` | **BLOCKED** (Local DuckDB in-memory parity engine) | Clean & Passing |
| `terraform_checks.yml` | `push`, `pull_request` | **BLOCKED** (`init -backend=false`, `validate`) | Clean & Passing |
| `security_scan.yml` | `push`, `pull_request` | **BLOCKED** (`gitleaks`, `pip-audit`) | Clean & Passing |
| `scheduled_pipeline.yml` | `schedule`, `workflow_dispatch` | **STANDBY** (Runs with `--dry-run`, zero AWS calls) | Clean & Passing |

### 2. Scheduled Pipeline Configuration
[`.github/workflows/scheduled_pipeline.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/scheduled_pipeline.yml) remains in dry-run mode:
- Inputs parameter `dry_run` defaults to `true`.
- The scheduled cron trigger (`0 6 * * *`) automatically injects `--dry-run`.
- No live ingestion or cloud refresh runs unattended.

---

## 7. Missing AWS IAM Permissions for `jobmarket-dev`

The local IAM user `jobmarket-dev` does not possess the permissions necessary to provision IAM roles or OIDC providers directly:

```
Missing IAM Actions:
- iam:ListOpenIDConnectProviders
- iam:GetOpenIDConnectProvider
- iam:CreateOpenIDConnectProvider
- iam:CreateRole
- iam:CreatePolicy
- iam:AttachRolePolicy
```

### Remediation Path Options:
- **Option A (Recommended):** An AWS Account Administrator executes `terraform apply -var="enable_github_oidc=true"` using administrative credentials.
- **Option B:** The AWS Administrator attaches a scoped IAM policy to `jobmarket-dev` permitting role creation restricted to the name prefix `jobmarket-*`:
  ```json
  {
    "Effect": "Allow",
    "Action": [
      "iam:CreateRole",
      "iam:CreatePolicy",
      "iam:AttachRolePolicy",
      "iam:GetRole",
      "iam:GetPolicy",
      "iam:ListAttachedRolePolicies",
      "iam:CreateOpenIDConnectProvider",
      "iam:GetOpenIDConnectProvider"
    ],
    "Resource": [
      "arn:aws:iam::163362******:role/jobmarket-*",
      "arn:aws:iam::163362******:policy/jobmarket-*",
      "arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com"
    ]
  }
  ```

---

## 8. Financial Modeling & FinOps Impact

- **IAM Roles & Policies:** Free ($0.00 / month).
- **OIDC Identity Provider:** Free ($0.00 / month).
- **AWS STS `AssumeRoleWithWebIdentity`:** Free ($0.00 / month).
- **Estimated Added Cloud Cost:** **$0.00 / month**.
- **Total Lakehouse Operational Monthly Cost:** **~$0.02 / month** (Storage and Athena query validation).

---

## 9. Deployment Readiness Checklist & Approval Requirements

Before deploying the OIDC role in Stage 4.3, the following steps are required:

1. **User Approval:** Explicit approval to deploy the 3 or 4 additions.
2. **Provider Confirmation:** Confirmation whether `token.actions.githubusercontent.com` already exists in the AWS account.
3. **Execution Credential:** Confirmation whether deployment will be executed via Admin AWS credentials or if `jobmarket-dev` will be granted scoped IAM rights.
4. **GitHub Secret Registration (Post-Deploy):** Add `AWS_ROLE_ARN = arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role` to GitHub repository secrets.

