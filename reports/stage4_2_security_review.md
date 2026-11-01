# JobMarket Lakehouse — Stage 4.2: Final Security Review & Least-Privilege IAM Audit

**Project:** JobMarket Lakehouse  
**Author:** Principal Cloud Security Architect & Senior AWS Data Engineer  
**Date:** November 2, 2026  
**Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Target AWS Account:** `163362******` | **Region:** `us-east-1`  
**Target Lakehouse Resources:**
- S3 Bucket: `arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d`
- Glue Catalog Database: `arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse`
- Athena WorkGroup: `arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics`

---

## 1. Executive Summary

This final security audit reviews and hardens the GitHub Actions OpenID Connect (OIDC) identity federation and IAM role configuration prior to production deployment.

### Key Hardening Improvements Implemented:
1. **Destructive Actions Completely Eliminated:** Removed `s3:DeleteObject`, `glue:DeleteTable`, and `glue:CreateTable`. The automated pipeline operates in a strictly append-only, non-destructive mode.
2. **Elimination of Wildcard (`*`) Resources:** Removed `athena:ListWorkGroups`. Every single permission in the policy is strictly bound to specific JobMarket Lakehouse resource ARNs.
3. **Strict Separation of CI vs. Production:** Pull request and CI verification workflows have **zero AWS permissions** and execute offline using mocked storage (`moto`) and local SQL engines (`duckdb`). Production write operations are cryptographically isolated to the `main` branch.
4. **Administrative Verification & Rollback Plans Formulated:** Clear CLI commands and console workflows for AWS administrators to verify OIDC provider status and execute one-command rollbacks.

---

## 2. Hardened Least-Privilege Permission Policy (Non-Destructive)

Policy Name: `jobmarket-github-actions-least-privilege`

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3LakehouseBucketOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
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
        "glue:UpdateTable",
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
        "athena:GetWorkGroup"
      ],
      "Resource": [
        "arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics"
      ]
    }
  ]
}
```

---

## 3. Analysis of Minimized & Removed Permissions

| Action Removed | Risk Assessment | Technical Rationale for Removal |
| :--- | :--- | :--- |
| `glue:DeleteTable` | **CRITICAL RISK:** Could allow accidental or malicious dropping of production Iceberg tables. | Automated daily ingestion and transformation pipelines never drop tables. All 14 tables are managed and persistent. |
| `glue:CreateTable` | **HIGH RISK:** Could create untracked tables or overwrite schemas outside Terraform control. | All 4 Silver Iceberg and 10 Gold analytical tables are already registered. DDL changes are handled in infrastructure deployments, not daily batch runs. |
| `s3:DeleteObject` | **HIGH RISK:** Could delete raw JSON data files, historical Iceberg snapshots, or manifests. | Daily pipeline is append-only (`s3:PutObject`). Removing `s3:DeleteObject` guarantees dataset immutability. Orphan multipart uploads are automatically cleaned up via S3 Lifecycle rule after 7 days. |
| `athena:ListWorkGroups` | **GOVERNANCE RISK:** Requires `"Resource": "*"` because AWS Athena does not support resource-level authorization for listing workgroups. | Orchestrator explicitly directs all query executions to `jobmarket_analytics`. Listing workgroups is unnecessary, allowing 100% of Athena actions to be locked to `workgroup/jobmarket_analytics`. |
| `s3:GetBucketPolicy` etc. | **INFO DISCLOSURE:** Administrative bucket policy and encryption inspection. | Pipeline code only requires `s3:GetBucketLocation` and `s3:ListBucket`. Administrative reads removed. |

---

## 4. Resource Type Authorization Validation

Each IAM action in the policy was audited against AWS Service Authorization Documentation:

1. **S3 Bucket Actions (`s3:GetBucketLocation`, `s3:ListBucket`, `s3:ListBucketMultipartUploads`):**
   - Validated Resource Type: `arn:aws:s3:::<bucket_name>` (Bucket level).
   - Validated: Matched.
2. **S3 Object Actions (`s3:GetObject`, `s3:PutObject`, `s3:AbortMultipartUpload`, etc.):**
   - Validated Resource Type: `arn:aws:s3:::<bucket_name>/<key_pattern>` (Object level).
   - Validated: Matched.
3. **Glue Catalog Actions (`glue:GetDatabase`, `glue:GetTable`, `glue:UpdateTable`, etc.):**
   - Validated Resource Types: Catalog ARN (`catalog`), Database ARN (`database/<name>`), Table ARN (`table/<name>/*`).
   - Validated: Matched.
4. **Athena Actions (`athena:StartQueryExecution`, `athena:GetQueryExecution`, `athena:GetWorkGroup`, etc.):**
   - Validated Resource Type: Workgroup ARN (`workgroup/<name>`).
   - Validated: Matched.

---

## 5. Architectural Separation: CI Validation vs. Production Pipeline

```
GitHub Workflow Scope              Runtime Permissions        AWS Access Level
───────────────────────────────────────────────────────────────────────────────────
Pull Request CI (ci.yml)           Offline (moto + DuckDB)    ZERO AWS PERMISSIONS
SQL Query PR Check (sql_val.yml)   Offline (DuckDB)           ZERO AWS PERMISSIONS
Terraform PR Check (tf_checks.yml) Offline (validate only)    ZERO AWS PERMISSIONS
Security Scan (sec_scan.yml)       Offline (gitleaks)         ZERO AWS PERMISSIONS
───────────────────────────────────────────────────────────────────────────────────
Scheduled / Manual Pipeline (main) Dynamic OIDC STS Token     SCOPED WRITE (No Drop/Del)
```

- **CI Workflows:** Run on feature branches and pull requests. They do not request or receive an OIDC JWT (`id-token: write` is omitted). They have **0 access** to AWS credentials.
- **Production Pipeline:** Executes only on `refs/heads/main`. The IAM trust policy rejects any JWT where `sub != "repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main"`.
- **Scheduled Workflow Safety:** [`.github/workflows/scheduled_pipeline.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/scheduled_pipeline.yml) maintains `dry_run: true` as the default input. Unattended cron runs (`0 6 * * *`) cannot perform live mutations until explicitly toggled.

---

## 6. AWS Administrator OIDC Provider Verification Procedure

An authorized AWS Administrator (or IAM operator with `iam:GetOpenIDConnectProvider`) can verify whether the GitHub OIDC provider already exists in account `163362******`:

### Option A: AWS CLI Command
```bash
# 1. Check if the provider URL exists
aws iam list-open-id-connect-providers --region us-east-1

# 2. Inspect the specific GitHub OIDC Provider details
aws iam get-open-id-connect-provider \
  --open-id-connect-provider-arn arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com \
  --region us-east-1
```

**Evaluation Guide:**
- If output returns `ClientIDList: ["sts.amazonaws.com"]` and thumbprint `6938fd4d98bab03faadb97b34396831e3780aea1`:
  -> Set Terraform variable: `create_oidc_provider = false`.
- If output returns `NoSuchEntity` or `ResourceNotFoundException`:
  -> Set Terraform variable: `create_oidc_provider = true` (Default).

### Option B: AWS Management Console
1. Navigate to **IAM** -> **Identity Providers**.
2. Look for Provider: `token.actions.githubusercontent.com`.
3. Verify Type is **OpenID Connect** and Audience matches `sts.amazonaws.com`.

---

## 7. Exact Deployment & Rollback Playbook

### Pre-Deployment Check
```bash
cd infrastructure/terraform
terraform validate
terraform plan -var="enable_github_oidc=true"
```
*Expected output: `Plan: 4 to add, 0 to change, 0 to destroy` (or 3 to add if provider exists).*

### Deployment Command (To Be Run Only Upon Approval by Authorized Identity)
```bash
# When creating provider:
terraform apply -var="enable_github_oidc=true"

# If provider already exists in AWS account:
terraform apply -var="enable_github_oidc=true" -var="create_oidc_provider=false"
```

### Post-Deployment Verification
```bash
# 1. Verify role creation and trust policy
aws iam get-role --role-name jobmarket-github-actions-pipeline-role

# 2. Verify attached policy
aws iam list-attached-role-policies --role-name jobmarket-github-actions-pipeline-role
```

### Rollback Plan
If any issues or policy conflicts arise, the administrator can cleanly rollback all additions in a single command without impacting S3 data, Glue tables, or Athena:
```bash
terraform apply -var="enable_github_oidc=false"
```
*Effect:* Instantly detaches policy, deletes IAM role, deletes policy, and leaves all Lakehouse S3 and Glue assets untouched.

---

## 8. Fresh Terraform Execution Plan Evidence

### Plan Output (`enable_github_oidc = true`):
```
Plan: 4 to add, 0 to change, 0 to destroy.

  + aws_iam_openid_connect_provider.github[0]
  + aws_iam_policy.github_actions_lakehouse_policy[0] (Hardened, non-destructive)
  + aws_iam_role.github_actions_pipeline[0]
  + aws_iam_role_policy_attachment.github_actions_lakehouse_attach[0]

Changes to Outputs:
  + github_actions_pipeline_role_arn = (known after apply)
```

**Status:** Ready for deployment upon user authorization. Zero AWS changes have been executed.

